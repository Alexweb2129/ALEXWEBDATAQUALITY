"""Critério de aceite da v1.0: pelo menos 95% dos problemas plantados são detectados.

Para cada semente, a base de vendas é gerada duas vezes: sem e com problemas. A diferença
entre as duas mostra exatamente onde cada problema foi plantado. Depois, só as análises
automáticas do aplicativo são usadas (sem nada configurado à mão):

- qualidade (completude, unicidade, consistência, validade do esquema);
- regras **sugeridas** pelo próprio aplicativo (como o usuário as adotaria com um clique);
- potenciais valores atípicos pelo z-score robusto (MAD).

Um problema conta como detectado quando a célula (ou o registro, nos duplicados) é
sinalizada por alguma dessas análises.
"""

import csv
import io
from datetime import date

import pytest

from alexweb_core.datasets import SALES_ISSUES, sales_records
from alexweb_core.ingestion import load_file
from alexweb_core.quality import assess_quality
from alexweb_core.schema import convert, infer_schema
from alexweb_core.stats import OutlierMethod, detect_outliers
from alexweb_core.validation import RuleKind, evaluate_rules, suggest_rules

SEEDS = range(1, 21)
TODAY = date(2026, 12, 20)


def to_csv(records: list[dict[str, str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(records[0]), delimiter=";")
    writer.writeheader()
    writer.writerows(records)
    return buffer.getvalue().encode("utf-8")


def planted_issues(clean, dirty) -> list[tuple[str, int, str]]:
    """(tipo, registro, coluna) de cada problema, pela diferença entre as versões."""
    found = []
    for row, (before, after) in enumerate(zip(clean, dirty[: len(clean)], strict=True)):
        for column, old in before.items():
            new = after[column]
            if new == old:
                continue
            if new in ("", "NA"):
                kind = "ausente"
            elif new.strip() != new:
                kind = "espacos_extras"
            elif column == "canal":
                kind = "variante_de_caixa"
            elif column == "data_pedido":
                kind = "data_inexistente" if new == "31/02/2024" else "data_em_outro_formato"
            elif column == "quantidade":
                kind = "quantidade_negativa"
            elif column == "valor_total":
                kind = "valor_extremo"
            elif column == "cliente_cpf":
                kind = "cpf_invalido"
            else:
                raise AssertionError(f"problema não previsto em {column}")
            found.append((kind, row, column))
    found += [("duplicado", row, "") for row in range(len(clean), len(dirty))]
    return found


def detection(seed: int) -> tuple[int, int, list]:
    clean, dirty = sales_records(seed=seed, issues=False), sales_records(seed=seed)
    data = load_file("vendas.csv", to_csv(dirty)).data
    schema = infer_schema(data)
    typed = convert(data, schema)
    rules = [s.rule for s in suggest_rules(data, schema)]
    results = evaluate_rules(rules, data, typed, schema, TODAY)
    report = assess_quality(data, schema, typed, None, tuple(r.outcome() for r in results))
    violated = {}
    for r in results:
        if r.error is None:
            violated.setdefault(r.rule.column, set()).update(r.violated[r.violated].index)
    flagged_outliers = set(
        detect_outliers(typed.data["valor_total"], OutlierMethod.ROBUST).flagged.index
    )

    def detected(kind: str, row: int, column: str) -> bool:
        if kind == "ausente":
            return bool(typed.data[column].isna().iloc[row])
        if kind == "duplicado":
            return row in report.uniqueness.repeated
        if kind in ("espacos_extras", "variante_de_caixa", "data_em_outro_formato"):
            return bool(report.consistency.flags.loc[row, column])
        if kind == "data_inexistente":
            return bool(typed.nonconforming.loc[row, column])
        if kind == "valor_extremo":
            return row in flagged_outliers
        return row in violated.get(column, set())  # regras sugeridas (CPF, não negativo)

    issues = planted_issues(clean, dirty)
    missed = [i for i in issues if not detected(*i)]
    return len(issues) - len(missed), len(issues), missed


def test_planted_issue_positions_match_the_declared_counts():
    clean, dirty = sales_records(issues=False), sales_records()
    kinds = [k for k, _, _ in planted_issues(clean, dirty)]
    assert (
        kinds.count("ausente") == SALES_ISSUES["ausentes_uf"] + SALES_ISSUES["ausentes_satisfacao"]
    )
    assert kinds.count("duplicado") == SALES_ISSUES["registros_duplicados"]
    assert kinds.count("cpf_invalido") == SALES_ISSUES["cpf_invalido"]
    assert len(kinds) == sum(SALES_ISSUES.values())


def test_suggested_rules_cover_cpf_and_negative_quantity():
    data = load_file("vendas.csv", to_csv(sales_records())).data
    kinds = {(s.rule.kind, s.rule.column) for s in suggest_rules(data, infer_schema(data))}
    assert (RuleKind.CPF, "cliente_cpf") in kinds
    assert (RuleKind.NON_NEGATIVE, "quantidade") in kinds


@pytest.mark.parametrize("seed", [2024])
def test_every_planted_issue_is_detected(seed):
    found, total, missed = detection(seed)
    assert not missed, missed
    assert found == total == sum(SALES_ISSUES.values())


def test_detection_rate_across_seeds_is_at_least_95_percent():
    found = total = 0
    for seed in SEEDS:
        f, t, _ = detection(seed)
        found, total = found + f, total + t
    rate = found / total
    assert rate >= 0.95, f"taxa de detecção {rate:.1%} ({found}/{total})"
