"""Perfil de uma coluna: as análises adequadas à sua natureza estatística.

| Natureza | Análises |
|---|---|
| quantitativa discreta ou contínua | medidas descritivas, histograma e boxplot |
| qualitativa nominal ou binária | tabela de frequências e moda |
| qualitativa ordinal | frequências na ordem das categorias, acumulada e mediana |
| temporal | período coberto e registros por dia, mês ou ano |
| identificador | valores distintos e repetidos (média de um código não tem sentido) |
| texto livre | valores distintos e comprimento dos textos |
| constante ou vazia | apenas a descrição |
"""

from dataclasses import dataclass

import pandas as pd

from alexweb_core.schema import QUANTITATIVE, ColumnSchema, DataKind, StatKind
from alexweb_core.stats.descriptive import NumericSummary, describe_numeric
from alexweb_core.stats.distribution import (
    BoxplotStats,
    Histogram,
    TimeCounts,
    boxplot_stats,
    histogram,
    time_counts,
)
from alexweb_core.stats.frequencies import FrequencyTable, frequency_table


@dataclass(frozen=True)
class TextSummary:
    """Resumo de identificadores e textos livres."""

    n_distinct: int
    n_repeated_values: int
    """Valores distintos que aparecem mais de uma vez."""
    min_length: int | None = None
    mean_length: float | None = None
    max_length: int | None = None


@dataclass(frozen=True)
class ColumnProfile:
    """Resultado das análises de uma coluna (só os campos aplicáveis são preenchidos)."""

    name: str
    stat_kind: StatKind
    n_valid: int
    n_missing: int
    n_nonconforming: int
    numeric: NumericSummary | None = None
    histogram: Histogram | None = None
    boxplot: BoxplotStats | None = None
    frequencies: FrequencyTable | None = None
    time: TimeCounts | None = None
    text: TextSummary | None = None
    note: str | None = None


_NOTES = {
    StatKind.IDENTIFIER: (
        "Identificadores distinguem registros; medidas como média ou moda não têm "
        "significado. A repetição de valores é avaliada na qualidade (unicidade)."
    ),
    StatKind.CONSTANT: "Todos os valores são iguais: a coluna não varia.",
    StatKind.EMPTY: "A coluna não tem valores preenchidos.",
}


def _text_summary(values: pd.Series, with_lengths: bool) -> TextSummary:
    text = values.dropna().astype("string")
    counts = text.value_counts()
    summary = TextSummary(len(counts), int((counts > 1).sum()))
    if with_lengths and not text.empty:
        lengths = text.str.len()
        summary = TextSummary(
            summary.n_distinct,
            summary.n_repeated_values,
            int(lengths.min()),
            float(lengths.mean()),
            int(lengths.max()),
        )
    return summary


def profile_column(
    values: pd.Series, schema: ColumnSchema, n_nonconforming: int = 0
) -> ColumnProfile:
    """Analisa uma coluna da base tipada de acordo com o esquema.

    Args:
        values: coluna convertida para o tipo do esquema (valores não conformes ausentes).
        schema: tipo e natureza estatística da coluna.
        n_nonconforming: valores preenchidos na origem, mas incompatíveis com o tipo.
    """
    kind = schema.stat_kind
    n_missing = int(values.isna().sum()) - n_nonconforming
    base = {
        "name": schema.name,
        "stat_kind": kind,
        "n_valid": int(values.notna().sum()),
        "n_missing": n_missing,
        "n_nonconforming": n_nonconforming,
        "note": _NOTES.get(kind),
    }
    numeric_type = schema.kind in (DataKind.INTEGER, DataKind.DECIMAL)

    if kind in QUANTITATIVE and numeric_type:
        return ColumnProfile(
            **base,
            numeric=describe_numeric(values, n_nonconforming),
            histogram=histogram(values, integer=schema.kind is DataKind.INTEGER),
            boxplot=boxplot_stats(values),
        )
    if kind is StatKind.TEMPORAL:
        return ColumnProfile(**base, time=time_counts(values))
    if kind in (StatKind.NOMINAL, StatKind.BINARY):
        return ColumnProfile(**base, frequencies=frequency_table(values))
    if kind is StatKind.ORDINAL:
        order = schema.category_order
        note = None if order else "Informe a ordem das categorias no Data Explorer."
        return ColumnProfile(
            **{**base, "note": note}, frequencies=frequency_table(values, order=order)
        )
    if kind is StatKind.FREE_TEXT:
        return ColumnProfile(**base, text=_text_summary(values, with_lengths=True))
    if kind is StatKind.IDENTIFIER:
        return ColumnProfile(**base, text=_text_summary(values, with_lengths=False))
    if kind in QUANTITATIVE:
        # Natureza quantitativa num tipo não numérico (escolha incoerente do usuário).
        return ColumnProfile(
            **{**base, "note": "A natureza é quantitativa, mas o tipo não é numérico."},
            frequencies=frequency_table(values),
        )
    return ColumnProfile(**base)
