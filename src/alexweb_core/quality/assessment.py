"""Avaliação completa da qualidade: dimensões, DQS, padrões de ausência e achados."""

from dataclasses import dataclass, field

import pandas as pd

from alexweb_core.quality.dimensions import (
    ConsistencyDetail,
    DimensionScore,
    RuleOutcome,
    UniquenessDetail,
    ValidityDetail,
    completeness,
    consistency,
    uniqueness,
    validity,
)
from alexweb_core.quality.missingness import MissingPatterns, missing_patterns
from alexweb_core.quality.score import METHODOLOGY_VERSION, QualityScore, quality_score
from alexweb_core.schema import DatasetSchema, TypedDataset

MAX_FINDINGS = 50


@dataclass(frozen=True)
class QualityConfig:
    """Escolhas do usuário que afetam a avaliação.

    Attributes:
        optional_columns: colunas em que a ausência é aceitável (fora da completude).
        key_columns: colunas que identificam um registro (vazio: o registro inteiro).
        weights: peso de cada dimensão no DQS (padrão: todos iguais a 1).
    """

    optional_columns: tuple[str, ...] = ()
    key_columns: tuple[str, ...] = ()
    weights: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class Finding:
    """Um problema encontrado, em linguagem simples.

    Attributes:
        share: proporção afetada (dos registros da coluna ou da base).
        critical: alerta exibido ao lado do DQS (não altera a nota).
    """

    dimension: str
    column: str | None
    description: str
    count: int
    share: float
    critical: bool = False


@dataclass(frozen=True)
class QualityReport:
    """Resultado da avaliação de qualidade de uma base."""

    n_rows: int
    n_columns: int
    config: QualityConfig
    dimensions: dict[str, DimensionScore]
    score: QualityScore
    uniqueness: UniquenessDetail
    consistency: ConsistencyDetail
    validity: ValidityDetail
    missing: MissingPatterns
    findings: list[Finding]
    n_rules: int = 0
    methodology_version: str = METHODOLOGY_VERSION

    @property
    def alerts(self) -> list[Finding]:
        return [f for f in self.findings if f.critical]


def _fmt(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def _count(value: int, singular: str, plural: str) -> str:
    return f"{_fmt(value)} {singular if value == 1 else plural}"


def _findings(
    n: int,
    config: QualityConfig,
    missing: MissingPatterns,
    unique: tuple[DimensionScore, UniquenessDetail],
    consistent: ConsistencyDetail,
    valid: ValidityDetail,
) -> list[Finding]:
    found: list[Finding] = []
    if n == 0:
        return found
    for row in missing.by_column.itertuples():
        if row.ausentes and row.coluna not in config.optional_columns:
            empty = row.ausentes == n
            text = (
                "coluna inteiramente vazia"
                if empty
                else _count(row.ausentes, "valor ausente", "valores ausentes")
            )
            found.append(
                Finding("Completude", row.coluna, text, row.ausentes, row.percentual, empty)
            )

    score, detail = unique
    if score.affected:
        if detail.key:
            repeated = _count(score.affected, "repetição", "repetições")
            text = f"{repeated} da chave ({', '.join(detail.key)})"
        else:
            text = _count(
                score.affected,
                "registro repete um registro anterior",
                "registros repetem um registro anterior",
            )
        found.append(
            Finding("Unicidade", None, text, score.affected, score.affected / n, bool(detail.key))
        )

    for row in consistent.counts.itertuples():
        if row.celulas:
            text = f"{_count(row.celulas, 'célula', 'células')} com {row.verificacao}"
            found.append(Finding("Consistência", row.coluna, text, row.celulas, row.celulas / n))

    for row in valid.by_column.itertuples():
        if row.nao_conformes:
            count = _count(row.nao_conformes, "valor não conforme", "valores não conformes")
            text = f"{count} com o tipo {row.tipo}"
            found.append(
                Finding("Validade", row.coluna, text, row.nao_conformes, row.nao_conformes / n)
            )
    for row in valid.by_rule.itertuples():
        if row.ocorrencias:
            count = _count(row.ocorrencias, "valor não conforme", "valores não conformes")
            text = f"{count} com a regra “{row.regra}”"
            share = row.ocorrencias / n
            found.append(Finding("Validade", row.coluna, text, row.ocorrencias, share, row.critica))

    found.sort(key=lambda f: (not f.critical, -f.count))
    return found[:MAX_FINDINGS]


def assess_quality(
    data: pd.DataFrame,
    schema: DatasetSchema,
    typed: TypedDataset,
    config: QualityConfig | None = None,
    rules: tuple[RuleOutcome, ...] = (),
) -> QualityReport:
    """Avalia as quatro dimensões, calcula o DQS e lista os problemas encontrados.

    Args:
        data: base importada (texto, com ausentes já identificados).
        schema: esquema da base (tipos e natureza das colunas).
        typed: base convertida, com a máscara de valores não conformes.
        config: colunas opcionais, chave e pesos.
        rules: resultados das regras de validação do usuário.
    """
    config = config or QualityConfig()
    complete = completeness(data, config.optional_columns)
    unique = uniqueness(data, config.key_columns)
    consistent = consistency(data, schema)
    valid = validity(data, schema, typed.nonconforming, rules)
    dimensions = [complete, unique[0], consistent[0], valid[0]]
    missing = missing_patterns(data)
    return QualityReport(
        n_rows=len(data),
        n_columns=len(data.columns),
        config=config,
        dimensions={d.key: d for d in dimensions},
        score=quality_score(dimensions, config.weights),
        uniqueness=unique[1],
        consistency=consistent[1],
        validity=valid[1],
        missing=missing,
        findings=_findings(len(data), config, missing, unique, consistent[1], valid[1]),
        n_rules=len(rules),
    )
