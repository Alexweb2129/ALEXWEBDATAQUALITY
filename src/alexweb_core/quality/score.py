"""Data Quality Score (DQS): média ponderada das dimensões avaliáveis, de 0 a 100.

Metodologia própria do projeto (versão 1.0), inspirada nas dimensões descritas na
literatura de gestão de dados. **Não é um padrão estabelecido.** Um DQS de 100 significa
conformidade integral com os critérios avaliados, não que os dados sejam verdadeiros.
"""

from dataclasses import dataclass

from alexweb_core.quality.dimensions import DimensionScore

METHODOLOGY_VERSION = "1.0"
DIMENSION_KEYS = ("completude", "unicidade", "consistencia", "validade")
DEFAULT_WEIGHTS = dict.fromkeys(DIMENSION_KEYS, 1.0)


@dataclass(frozen=True)
class QualityScore:
    """DQS com a cobertura da avaliação.

    Attributes:
        value: de 0 a 100, ou ``None`` quando não calculável.
        covered: dimensões avaliadas (de 4).
        reason: motivo quando o DQS não é calculável.
    """

    value: float | None
    covered: int
    total: int
    weights: dict[str, float]
    reason: str | None = None

    @property
    def calculable(self) -> bool:
        return self.value is not None


def quality_score(
    dimensions: list[DimensionScore], weights: dict[str, float] | None = None
) -> QualityScore:
    """DQS = 100 · Σ(w·nota) / Σ(w), somando só as dimensões avaliáveis.

    Dimensões não avaliáveis são excluídas da média: nunca valem 0 nem 100.
    """
    weights = {**DEFAULT_WEIGHTS, **(weights or {})}
    if any(w <= 0 for w in weights.values()):
        raise ValueError("Os pesos devem ser positivos.")
    evaluable = [d for d in dimensions if d.evaluable]
    if not evaluable:
        return QualityScore(None, 0, len(dimensions), weights, "nenhuma dimensão pôde ser avaliada")
    total_weight = sum(weights[d.key] for d in evaluable)
    value = 100 * sum(weights[d.key] * d.score for d in evaluable) / total_weight
    return QualityScore(value, len(evaluable), len(dimensions), weights)


def display_score(value: float) -> float:
    """Nota de 0 a 100 com uma casa decimal, para exibição.

    Arredondamento comum, com uma exceção: um valor menor que 100 nunca é exibido como
    100 (99,97 aparece como 99,9), para não sugerir que não há problemas.
    """
    shown = round(value, 1)
    return 99.9 if shown == 100 and value < 100 else shown
