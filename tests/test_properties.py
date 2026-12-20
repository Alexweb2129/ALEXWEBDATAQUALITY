"""Testes de propriedade: invariantes conferidos em centenas de casos aleatórios.

Sem biblioteca extra: os casos são gerados com ``random.Random`` e sementes fixas, de
modo que uma falha é sempre reproduzível (a semente aparece na mensagem).
"""

import contextlib
import math
import random

import pandas as pd
import pytest

from alexweb_core.export import ExportFormat, export_dataset, looks_like_formula, neutralize
from alexweb_core.ingestion import load_file
from alexweb_core.quality import assess_quality
from alexweb_core.schema import NumberFormat, convert, infer_schema
from alexweb_core.stats import (
    OutlierMethod,
    describe_numeric,
    detect_outliers,
    pair_stats,
    quantile,
)
from alexweb_core.treatment import (
    CaseMode,
    ChangeCase,
    ImputationMethod,
    RemoveDuplicates,
    RemoveRows,
    ReplaceValue,
    RowCondition,
    TrimSpaces,
    UnifyVariants,
    apply_operations,
    propose_imputation,
)

CASES = 60


def numbers(rng: random.Random, n: int | None = None) -> pd.Series:
    n = n if n is not None else rng.randint(1, 60)
    kind = rng.choice(["normal", "uniforme", "inteiros", "repetidos"])
    if kind == "normal":
        values = [rng.gauss(rng.uniform(-100, 100), rng.uniform(0.1, 50)) for _ in range(n)]
    elif kind == "uniforme":
        values = [rng.uniform(-1e6, 1e6) for _ in range(n)]
    elif kind == "inteiros":
        values = [rng.randint(-50, 50) for _ in range(n)]
    else:
        values = [rng.choice([1.0, 2.0, 2.0, 3.0]) for _ in range(n)]
    return pd.Series(values, dtype="float64")


@pytest.mark.parametrize("seed", range(CASES))
def test_descriptive_invariants(seed):
    rng = random.Random(seed)
    x = numbers(rng)
    s = describe_numeric(x)
    assert s.minimum.value <= s.q1.value <= s.median.value <= s.q3.value <= s.maximum.value
    assert s.minimum.value - 1e-9 <= s.mean.value <= s.maximum.value + 1e-9
    if s.variance.applicable:
        assert s.variance.value >= 0
        # variância amostral = populacional · n/(n − 1)
        n = s.n_valid
        assert s.variance.value == pytest.approx(s.variance_population.value * n / (n - 1))
    ps = sorted(rng.random() for _ in range(5))
    qs = [quantile(x, p) for p in ps]
    assert qs == sorted(qs), seed


@pytest.mark.parametrize("seed", range(CASES))
def test_outlier_invariants(seed):
    rng = random.Random(seed)
    x = numbers(rng, rng.randint(1, 80))
    original = x.copy()
    for method in OutlierMethod:
        r = detect_outliers(x, method)
        if not r.applicable:
            assert r.n_flagged == 0 and r.reason
            continue
        assert r.lower <= r.upper
        inside = x[(x >= r.lower) & (x <= r.upper)]
        assert r.n_flagged + len(inside) == r.n_valid  # cada valor fica de um lado só
        assert ((r.flagged < r.lower) | (r.flagged > r.upper)).all()
        assert r.n_below + r.n_above == r.n_flagged
    pd.testing.assert_series_equal(x, original)  # nada é removido nem alterado


@pytest.mark.parametrize("seed", range(CASES))
def test_correlation_invariants(seed):
    rng = random.Random(seed)
    n = rng.randint(0, 40)
    x = numbers(rng, n).rename("x")
    y = (x * rng.uniform(-3, 3) + numbers(rng, n) * rng.uniform(0, 5)).rename("y")
    p, q = pair_stats(x, y), pair_stats(y.rename("x"), x.rename("y"))
    for measure in ("pearson", "spearman", "covariance"):
        a, b = getattr(p, measure), getattr(q, measure)
        assert a.applicable == b.applicable
        if a.applicable:
            assert a.value == pytest.approx(b.value, abs=1e-9)  # simetria
    if p.pearson.applicable:
        assert -1 <= p.pearson.value <= 1 and -1 <= p.spearman.value <= 1
        # Pearson não muda com transformação linear crescente; Spearman, com monotônica
        scaled = pair_stats((x * 7 + 3).rename("x"), y)
        assert scaled.pearson.value == pytest.approx(p.pearson.value, abs=1e-9)
        if (x > 0).all():
            logged = pair_stats(x.map(math.log).rename("x"), y)
            assert logged.spearman.value == pytest.approx(p.spearman.value, abs=1e-9)


TEXTS = ["São Paulo", "são paulo", "SAO PAULO", " Rio ", "Rio", "rio", "=1+1", "-abc", ""]


def random_frame(rng: random.Random) -> pd.DataFrame:
    n = rng.randint(1, 30)
    rows = []
    for _ in range(n):
        number = rng.choice(
            [None, str(rng.randint(-20, 200)), f"{rng.uniform(-5, 5):.2f}".replace(".", ",")]
        )
        text = rng.choice(TEXTS + [None])
        rows.append((str(rng.randint(1, 8)), text or None, number))
    return pd.DataFrame(rows, columns=["id", "cidade", "valor"], dtype="string")


def random_operations(rng: random.Random, data: pd.DataFrame, schema) -> list:
    pool = [
        lambda: TrimSpaces("cidade"),
        lambda: UnifyVariants("cidade"),
        lambda: ChangeCase("cidade", rng.choice(list(CaseMode))),
        lambda: RemoveDuplicates(rng.choice([(), ("id",)])),
        lambda: RemoveRows("cidade", RowCondition.MISSING),
        lambda: ReplaceValue("cidade", "Rio", rng.choice(["Rio de Janeiro", ""])),
    ]
    ops = [rng.choice(pool)() for _ in range(rng.randint(1, 6))]
    with contextlib.suppress(ValueError):
        ops.append(
            propose_imputation(data, schema, "cidade", ImputationMethod.CONSTANT, "x").operation
        )
    return ops


@pytest.mark.parametrize("seed", range(CASES))
def test_treatment_undo_is_exact_and_original_untouched(seed):
    rng = random.Random(seed)
    data = random_frame(rng)
    snapshot = data.copy()
    schema = infer_schema(data)
    ops = random_operations(rng, data, schema)
    states = [apply_operations(data, schema, ops[:k]) for k in range(len(ops) + 1)]
    pd.testing.assert_frame_equal(data, snapshot)
    for k in range(len(ops), 0, -1):
        pd.testing.assert_frame_equal(
            apply_operations(data, schema, ops[: k - 1]).data, states[k - 1].data
        )
    final = states[-1]
    assert 0 <= final.n_imputed <= final.data.size  # imputa só células da própria base
    assert set(final.data.index) <= set(snapshot.index)  # só remove, nunca cria registros
    assert all(str(t) == "string" for t in final.data.dtypes)


@pytest.mark.parametrize("seed", range(CASES))
def test_quality_score_is_bounded(seed):
    rng = random.Random(seed)
    data = random_frame(rng)
    schema = infer_schema(data)
    report = assess_quality(data, schema, convert(data, schema))
    for dimension in report.dimensions.values():
        assert 0 <= dimension.affected <= dimension.evaluated
        if dimension.evaluable:
            assert 0 <= dimension.score <= 1
    if report.score.calculable:
        assert 0 <= report.score.value <= 100


@pytest.mark.parametrize("seed", range(CASES))
@pytest.mark.parametrize("fmt", [ExportFormat.CSV_BR, ExportFormat.CSV_INTL])
def test_export_reimport_round_trip(seed, fmt):
    rng = random.Random(seed)
    n = rng.randint(2, 40)
    data = pd.DataFrame(
        {
            "inteiro": [str(rng.randint(-(10**6), 10**6)) for _ in range(n)],
            "decimal": [
                f"{rng.uniform(-1e4, 1e4):.{rng.randint(1, 4)}f}".replace(".", ",")
                for _ in range(n)
            ],
            "texto": [rng.choice(["ana", "Bia", "=SOMA(1)", "x y", None]) for _ in range(n)],
        },
        dtype="string",
    )
    schema = infer_schema(data)
    typed = convert(data, schema)
    result = export_dataset(data, typed, schema, fmt, protect=False)
    back = load_file(result.file_name, result.content).data
    prefer = NumberFormat.BR if fmt is ExportFormat.CSV_BR else NumberFormat.INTL
    back_typed = convert(back, infer_schema(back, prefer))
    for column in ("inteiro", "decimal"):
        a = typed.data[column].astype("float64").reset_index(drop=True)
        b = back_typed.data[column].astype("float64").reset_index(drop=True)
        pd.testing.assert_series_equal(a, b, check_names=False)
    assert back["texto"].tolist() == data["texto"].tolist()


@pytest.mark.parametrize("seed", range(CASES))
def test_neutralize_invariants(seed):
    rng = random.Random(seed)
    alphabet = "=+-@\t\rabc123,. "
    text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 8)))
    safe = neutralize(text)
    assert not looks_like_formula(safe)  # o resultado nunca é uma fórmula
    assert safe in (text, "'" + text)
    number = f"{rng.uniform(-1e5, 1e5):.2f}"
    assert neutralize(number) == number  # números negativos ficam intactos
    assert neutralize(number.replace(".", ",")) == number.replace(".", ",")
