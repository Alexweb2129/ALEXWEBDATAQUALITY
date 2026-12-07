"""Estruturas do esquema: tipo computacional e natureza estatística de cada coluna.

O **tipo computacional** diz como o valor é armazenado e interpretado (texto, número,
data). A **natureza estatística** diz que análises fazem sentido. As duas coisas são
diferentes: um CPF é formado por dígitos, mas não é uma quantidade, e calcular a sua
média não tem significado.
"""

from dataclasses import dataclass, field, replace
from enum import StrEnum


class DataKind(StrEnum):
    """Tipo computacional da coluna."""

    TEXT = "texto"
    INTEGER = "inteiro"
    DECIMAL = "decimal"
    DATE = "data"
    DATETIME = "data e hora"
    BOOLEAN = "lógico"


class StatKind(StrEnum):
    """Natureza estatística da variável."""

    NOMINAL = "qualitativa nominal"
    ORDINAL = "qualitativa ordinal"
    DISCRETE = "quantitativa discreta"
    CONTINUOUS = "quantitativa contínua"
    TEMPORAL = "temporal"
    IDENTIFIER = "identificador"
    BINARY = "binária"
    FREE_TEXT = "texto livre"
    CONSTANT = "constante"
    EMPTY = "vazia"


class NumberFormat(StrEnum):
    """Convenção de separadores numéricos."""

    BR = "brasileiro"  # 1.234,56
    INTL = "internacional"  # 1,234.56 ou 1234.56


class DateOrder(StrEnum):
    """Ordem dos componentes de datas escritas com barras, hífens ou pontos."""

    DMY = "dia/mês/ano"
    MDY = "mês/dia/ano"


QUANTITATIVE = {StatKind.DISCRETE, StatKind.CONTINUOUS}

ALLOWED_STAT_KINDS: dict[DataKind, tuple[StatKind, ...]] = {
    DataKind.TEXT: (
        StatKind.NOMINAL,
        StatKind.ORDINAL,
        StatKind.BINARY,
        StatKind.IDENTIFIER,
        StatKind.FREE_TEXT,
        StatKind.CONSTANT,
        StatKind.EMPTY,
    ),
    DataKind.INTEGER: (
        StatKind.DISCRETE,
        StatKind.CONTINUOUS,
        StatKind.NOMINAL,
        StatKind.ORDINAL,
        StatKind.BINARY,
        StatKind.IDENTIFIER,
        StatKind.CONSTANT,
    ),
    DataKind.DECIMAL: (StatKind.CONTINUOUS, StatKind.DISCRETE, StatKind.CONSTANT),
    DataKind.DATE: (StatKind.TEMPORAL, StatKind.CONSTANT),
    DataKind.DATETIME: (StatKind.TEMPORAL, StatKind.CONSTANT),
    DataKind.BOOLEAN: (StatKind.BINARY, StatKind.CONSTANT),
}
"""Combinações válidas entre tipo computacional e natureza estatística."""


@dataclass(frozen=True)
class ColumnSchema:
    """Esquema de uma coluna, com a evidência que sustenta a classificação.

    Attributes:
        n_valid: valores não ausentes.
        n_conforming: valores não ausentes compatíveis com o tipo computacional.
        nonconforming_examples: até 5 valores distintos incompatíveis com o tipo.
        reason: justificativa da classificação, em linguagem simples.
        notes: alertas que pedem atenção ou confirmação do usuário.
        ambiguous: verdadeiro quando a interpretação depende de uma escolha do usuário
            (por exemplo, datas que podem ser dia/mês ou mês/dia).
        unit: símbolo removido dos valores numéricos (``R$`` ou ``%``).
        category_order: ordem das categorias de uma variável ordinal.
        user_defined: verdadeiro quando o usuário alterou a classificação automática.
    """

    name: str
    kind: DataKind
    stat_kind: StatKind
    n_valid: int
    n_conforming: int
    n_distinct: int
    number_format: NumberFormat | None = None
    date_order: DateOrder | None = None
    nonconforming_examples: tuple[str, ...] = ()
    reason: str = ""
    notes: tuple[str, ...] = ()
    ambiguous: bool = False
    unit: str | None = None
    category_order: tuple[str, ...] | None = None
    user_defined: bool = False

    @property
    def n_nonconforming(self) -> int:
        return self.n_valid - self.n_conforming

    @property
    def conformity(self) -> float | None:
        """Proporção de valores compatíveis com o tipo (``None`` se não há valores)."""
        return self.n_conforming / self.n_valid if self.n_valid else None

    def with_changes(self, **changes) -> "ColumnSchema":
        return replace(self, **changes)


@dataclass
class DatasetSchema:
    """Esquema da base: uma entrada por coluna, na ordem original."""

    columns: dict[str, ColumnSchema] = field(default_factory=dict)
    confirmed: bool = False

    def __getitem__(self, name: str) -> ColumnSchema:
        return self.columns[name]

    def __iter__(self):
        return iter(self.columns.values())

    def __len__(self) -> int:
        return len(self.columns)

    @property
    def ambiguous_columns(self) -> list[str]:
        return [c.name for c in self if c.ambiguous]
