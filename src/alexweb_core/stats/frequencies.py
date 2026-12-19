"""Tabelas de frequência de variáveis qualitativas, lógicas e discretas.

Os percentuais são calculados sobre os **valores válidos** (sem ausentes); a quantidade
de ausentes é informada à parte. Em variáveis ordinais as categorias seguem a ordem
informada pelo usuário, com frequência acumulada e categoria mediana.
"""

from dataclasses import dataclass

import pandas as pd

MAX_CATEGORIES = 30
OTHERS_LABEL = "Outras"
BOOLEAN_LABELS = {True: "verdadeiro", False: "falso"}


@dataclass(frozen=True)
class FrequencyTable:
    """Frequências de uma variável.

    Attributes:
        table: colunas ``categoria``, ``frequencia``, ``percentual`` (0 a 1) e
            ``percentual_acumulado``, na ordem de exibição.
        n_categories: categorias distintas encontradas (antes do agrupamento).
        grouped: categorias reunidas na linha "Outras" (0 se nenhuma).
        median_category: categoria mediana (só para variáveis ordinais).
        out_of_order: valores ausentes da ordem informada (só para ordinais).
    """

    table: pd.DataFrame
    n_valid: int
    n_missing: int
    n_categories: int
    grouped: int = 0
    median_category: str | None = None
    out_of_order: tuple[str, ...] = ()

    @property
    def modes(self) -> list[str]:
        """Categorias mais frequentes (excluída a linha "Outras")."""
        rows = self.table[self.table["categoria"] != OTHERS_LABEL]
        if rows.empty:
            return []
        top = rows["frequencia"].max()
        return rows.loc[rows["frequencia"] == top, "categoria"].tolist()


def _labels(values: pd.Series) -> pd.Series:
    if str(values.dtype) == "boolean":
        return values.dropna().map(BOOLEAN_LABELS)
    return values.dropna().astype("string").map(str)


def frequency_table(
    values: pd.Series,
    order: tuple[str, ...] | None = None,
    max_categories: int = MAX_CATEGORIES,
) -> FrequencyTable:
    """Frequências absolutas e relativas.

    Args:
        values: coluna convertida (texto, lógico ou inteiro).
        order: ordem das categorias de uma variável ordinal. Sem ordem, as categorias
            aparecem da mais para a menos frequente (empates em ordem alfabética).
        max_categories: acima deste número, as categorias menos frequentes são reunidas
            em "Outras" (nunca em variáveis ordinais, cuja ordem importa).
    """
    labels = _labels(values)
    n_valid, n_missing = len(labels), int(values.isna().sum())
    counts = labels.value_counts()
    n_categories = len(counts)
    grouped = 0
    median_category = None
    out_of_order: tuple[str, ...] = ()

    if order:
        out_of_order = tuple(sorted(set(counts.index) - set(order)))
        counts = counts.reindex(list(order) + list(out_of_order), fill_value=0)
    else:
        counts = counts.sort_index().sort_values(ascending=False, kind="stable")
        if len(counts) > max_categories:
            kept = counts.iloc[: max_categories - 1]
            grouped = len(counts) - len(kept)
            counts = pd.concat(
                [kept, pd.Series({OTHERS_LABEL: int(counts.iloc[len(kept) :].sum())})]
            )

    table = pd.DataFrame(
        {"categoria": counts.index.astype(str), "frequencia": counts.to_numpy(dtype="int64")}
    )
    table["percentual"] = table["frequencia"] / n_valid if n_valid else 0.0
    table["percentual_acumulado"] = table["percentual"].cumsum()

    if order and n_valid:
        ordered = table[table["categoria"].isin(order)]
        reached = ordered[ordered["frequencia"].cumsum() >= n_valid / 2]
        median_category = reached["categoria"].iloc[0] if not reached.empty else None

    return FrequencyTable(
        table.reset_index(drop=True),
        n_valid,
        n_missing,
        n_categories,
        grouped,
        median_category,
        out_of_order,
    )
