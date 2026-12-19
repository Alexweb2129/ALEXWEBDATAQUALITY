"""Dimensões de qualidade e DQS: exemplo calculado à mão (docs/metodologia/dqs.md).

Base de 5 registros, chave ``id``:

| id | cidade     | valor |
|----|------------|-------|
| 1  | São Paulo  | 100   |
| 2  | são paulo  | 250   |
| 3  | (vazio)    | -30   |
| 3  | Rio        | 80    |
| 5  | "Rio "     | (vazio) |

- Completude: 2 ausentes em 5 × 3 = 15 células → 1 − 2/15 = 13/15
- Unicidade (chave id): o id 3 se repete uma vez em 5 chaves → 1 − 1/5 = 0,8
- Consistência: 4 células de texto preenchidas; "são paulo" é variante de "São Paulo"
  (empate 1 a 1: vale a que aparece primeiro) e "Rio " tem espaço extra → 1 − 2/4 = 0,5
- Validade (só o esquema): 13 células preenchidas, todas conformes → 1
- DQS = 100 · (13/15 + 0,8 + 0,5 + 1) / 4 = 79,1666…
- Com a regra "valor ≥ 0" (v0.5): −30 viola → V = 12/13 e DQS = 77,2436…
"""

import pandas as pd
import pytest

from alexweb_core.quality import (
    VARIANT,
    WHITESPACE,
    QualityConfig,
    RuleOutcome,
    assess_quality,
    date_signature,
    fold,
    missing_patterns,
    quality_score,
    uniqueness,
)
from alexweb_core.schema import convert, infer_schema


def frame(rows: list[tuple], columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=columns, dtype="string")


EXAMPLE = frame(
    [
        ("1", "São Paulo", "100"),
        ("2", "são paulo", "250"),
        ("3", None, "-30"),
        ("3", "Rio", "80"),
        ("5", "Rio ", None),
    ],
    ["id", "cidade", "valor"],
)


def assess(data: pd.DataFrame, config: QualityConfig | None = None, rules=()):
    schema = infer_schema(data)
    return assess_quality(data, schema, convert(data, schema), config, rules)


def negative_rule(data: pd.DataFrame) -> RuleOutcome:
    schema = infer_schema(data)
    values = convert(data, schema).data["valor"]
    return RuleOutcome("valor ≥ 0", "valor", (values < 0).fillna(False))


def test_hand_calculated_example():
    report = assess(EXAMPLE, QualityConfig(key_columns=("id",)))
    d = report.dimensions
    assert (d["completude"].affected, d["completude"].evaluated) == (2, 15)
    assert (d["unicidade"].affected, d["unicidade"].evaluated) == (1, 5)
    assert (d["consistencia"].affected, d["consistencia"].evaluated) == (2, 4)
    assert (d["validade"].affected, d["validade"].evaluated) == (0, 13)
    expected = 100 * (13 / 15 + 0.8 + 0.5 + 1) / 4
    assert report.score.value == pytest.approx(expected, abs=1e-9)
    assert round(report.score.value, 1) == 79.2
    assert report.score.covered == 4


def test_hand_calculated_example_with_rule():
    report = assess(EXAMPLE, QualityConfig(key_columns=("id",)), (negative_rule(EXAMPLE),))
    assert report.dimensions["validade"].affected == 1
    expected = 100 * (13 / 15 + 0.8 + 0.5 + 12 / 13) / 4
    assert report.score.value == pytest.approx(expected, abs=1e-9)
    assert round(report.score.value, 1) == 77.2
    assert report.n_rules == 1


def test_example_after_treatment():
    # Espaços aparados, caixa padronizada e valor ausente imputado pela mediana de
    # {100, 250, −30, 80} = 90. C = 14/15, U = 0,8, K = 1, V = 1 − 1/14 → DQS 91,5.
    treated = frame(
        [
            ("1", "São Paulo", "100"),
            ("2", "São Paulo", "250"),
            ("3", None, "-30"),
            ("3", "Rio", "80"),
            ("5", "Rio", "90"),
        ],
        ["id", "cidade", "valor"],
    )
    report = assess(treated, QualityConfig(key_columns=("id",)), (negative_rule(treated),))
    expected = 100 * (14 / 15 + 0.8 + 1 + 13 / 14) / 4
    assert report.score.value == pytest.approx(expected, abs=1e-9)
    assert round(report.score.value, 1) == 91.5


def test_consistency_details():
    report = assess(EXAMPLE)
    counts = report.consistency.counts.set_index("verificacao")["celulas"]
    assert counts[VARIANT] == 1 and counts[WHITESPACE] == 1
    examples = report.consistency.examples
    variant = examples[examples["verificacao"] == VARIANT].iloc[0]
    assert (variant["valor"], variant["predominante"]) == ("são paulo", "São Paulo")
    assert report.consistency.checked_columns == ("cidade",)


def test_overlapping_rules_count_each_cell_once():
    rule = negative_rule(EXAMPLE)
    twice = assess(
        EXAMPLE, rules=(rule, RuleOutcome("valor entre 0 e 1000", "valor", rule.violated))
    )
    assert twice.dimensions["validade"].affected == 1
    assert twice.validity.by_rule["ocorrencias"].tolist() == [1, 1]


def test_uniqueness_without_key_counts_extra_copies():
    # Três registros iguais contam 2 repetições; o registro vazio fica fora.
    data = frame([("a", "1"), ("a", "1"), ("a", "1"), ("b", "2"), (None, None)], ["x", "y"])
    score, detail = uniqueness(data)
    assert (score.affected, score.evaluated) == (2, 4)
    assert detail.excluded == 1 and detail.groups == 1
    assert list(detail.involved) == [0, 1, 2]
    deduplicated = data.drop_duplicates()
    assert uniqueness(deduplicated)[0].score == 1


def test_uniqueness_with_key_ignores_incomplete_keys():
    data = frame([("1", "a"), ("1", "b"), (None, "c")], ["id", "nome"])
    score, detail = uniqueness(data, ("id",))
    assert (score.affected, score.evaluated, detail.excluded) == (1, 2, 1)


def test_perfect_base_scores_100():
    data = frame([("1", "Ana"), ("2", "Bia"), ("3", "Caio")], ["id", "nome"])
    report = assess(data)
    assert report.score.value == 100
    assert report.findings == []


def test_empty_base_is_not_calculable():
    report = assess(frame([], ["id", "nome"]))
    assert report.score.value is None and not report.score.calculable
    assert report.score.covered == 0
    assert all(not d.evaluable and d.reason for d in report.dimensions.values())


def test_all_missing_base():
    # Completude 0; as demais dimensões não são avaliáveis e ficam fora da média.
    report = assess(frame([(None, None), (None, None)], ["a", "b"]))
    assert report.dimensions["completude"].score == 0
    assert report.score.value == 0 and report.score.covered == 1


def test_optional_columns_leave_completeness():
    report = assess(EXAMPLE, QualityConfig(optional_columns=("cidade", "valor")))
    assert (
        report.dimensions["completude"].affected,
        report.dimensions["completude"].evaluated,
    ) == (0, 5)


def test_weights():
    report = assess(EXAMPLE, QualityConfig(key_columns=("id",), weights={"completude": 2}))
    expected = 100 * (2 * 13 / 15 + 0.8 + 0.5 + 1) / 5
    assert report.score.value == pytest.approx(expected, abs=1e-9)
    with pytest.raises(ValueError):
        quality_score(list(report.dimensions.values()), {"validade": 0})


def test_score_ignores_row_order():
    config = QualityConfig(key_columns=("id",))
    shuffled = EXAMPLE.iloc[[4, 2, 0, 3, 1]]
    assert assess(shuffled, config).score.value == pytest.approx(
        assess(EXAMPLE, config).score.value
    )


def test_date_format_check():
    data = frame([("01/03/2024",), ("15/03/2024",), ("2024-03-20",), ("5/3/2024",)], ["quando"])
    report = assess(data)
    assert report.dimensions["consistencia"].affected == 1  # só a data ISO
    assert date_signature("01/03/2024") == date_signature("5/3/2024") == "N/N/AAAA"
    assert date_signature("2024-03-20") == "AAAA-N-N"


def test_fold():
    assert fold("  São   PAULO ") == "sao paulo"


def test_missing_patterns():
    data = frame(
        [("1", None, None), ("2", None, None), ("3", "x", None), ("4", "y", "z")], ["a", "b", "c"]
    )
    m = missing_patterns(data)
    assert m.by_column["ausentes"].tolist() == [0, 2, 3]
    assert (m.complete_rows, m.rows_with_missing, m.n_patterns) == (1, 3, 2)
    assert m.patterns["colunas"].tolist() == [("b", "c"), ("c",)]
    assert m.patterns["registros"].tolist() == [2, 1]


def test_findings_and_alerts():
    data = frame([("1", None), ("1", None)], ["id", "vazia"])
    report = assess(data, QualityConfig(key_columns=("id",)))
    alerts = [f.description for f in report.alerts]
    assert "coluna inteiramente vazia" in alerts
    assert any("repetição da chave" in a for a in alerts)


def test_display_score_never_shows_100_with_problems():
    from alexweb_core.quality import display_score

    assert display_score(100) == 100
    assert display_score(99.97) == 99.9
    assert display_score(79.1666) == 79.2
    assert display_score(0.04) == 0.0
