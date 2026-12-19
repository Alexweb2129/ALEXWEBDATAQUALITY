"""Dados dos gráficos exploratórios: histograma, boxplot e série temporal.

Os gráficos são desenhados pela interface, mas os intervalos, contagens e limites são
calculados aqui, para que sigam as convenções do projeto e possam ser testados.
"""

import math
from dataclasses import dataclass

import pandas as pd

from alexweb_core.stats.descriptive import quantile

MAX_BINS = 60
MAX_DISTINCT_FOR_INTEGER_BARS = 30
MAX_OUTLIER_POINTS = 500
INTEGER_BARS_RULE = "um intervalo por valor inteiro"


@dataclass(frozen=True)
class Histogram:
    """Intervalos ``[início, fim)`` (o último fechado) e contagens.

    Attributes:
        bins: colunas ``inicio``, ``fim`` e ``frequencia``.
        rule: regra usada para definir os intervalos, em português.
    """

    bins: pd.DataFrame
    rule: str
    width: float


@dataclass(frozen=True)
class BoxplotStats:
    """Elementos do boxplot (bigodes de Tukey, 1,5 × IQR).

    Os bigodes vão até o valor observado mais extremo dentro das cercas. Valores fora das
    cercas são **potenciais valores atípicos**: nada é removido.
    """

    q1: float
    median: float
    q3: float
    iqr: float
    lower_fence: float
    upper_fence: float
    whisker_low: float
    whisker_high: float
    n_below: int
    n_above: int
    note: str | None = None
    outliers: tuple[float, ...] = ()
    """Valores fora das cercas, ordenados (até ``MAX_OUTLIER_POINTS``, para o gráfico)."""


@dataclass(frozen=True)
class TimeCounts:
    """Contagem de registros por período, com os períodos sem registros incluídos."""

    counts: pd.DataFrame  # colunas: periodo (texto), inicio (data), frequencia
    granularity: str
    first: pd.Timestamp
    last: pd.Timestamp
    span_days: int


def histogram(values: pd.Series, integer: bool = False) -> Histogram | None:
    """Intervalos do histograma; ``None`` quando não há valores.

    - Inteiros com até 30 valores distintos: um intervalo por valor inteiro.
    - Demais casos: largura de Freedman–Diaconis, h = 2·IQR·n^(−1/3); quando IQR = 0,
      regra de Sturges, k = ⌈log₂ n⌉ + 1 intervalos. No máximo 60 intervalos.
    """
    x = values.dropna().astype("float64")
    n = len(x)
    if n == 0:
        return None
    low, high = float(x.min()), float(x.max())
    span = high - low

    if integer and x.nunique() <= MAX_DISTINCT_FOR_INTEGER_BARS:
        width, k, low = 1.0, int(span) + 1, low - 0.5
        rule = INTEGER_BARS_RULE
    elif span == 0:
        width, k, rule = 1.0, 1, "todos os valores são iguais"
        low -= 0.5
    else:
        iqr = quantile(x, 0.75) - quantile(x, 0.25)
        if iqr > 0:
            width = 2 * iqr / n ** (1 / 3)
            rule = "Freedman–Diaconis"
        else:
            width = span / (math.ceil(math.log2(n)) + 1)
            rule = "Sturges (o intervalo interquartil é zero)"
        k = max(1, math.ceil(span / width))
        if k > MAX_BINS:
            k, width = MAX_BINS, span / MAX_BINS
            rule += f", limitado a {MAX_BINS} intervalos"

    index = ((x - low) // width).clip(upper=k - 1).astype("int64")
    counts = index.value_counts().reindex(range(k), fill_value=0)
    bins = pd.DataFrame(
        {
            "inicio": [low + i * width for i in range(k)],
            "fim": [low + (i + 1) * width for i in range(k)],
            "frequencia": counts.to_numpy(dtype="int64"),
        }
    )
    return Histogram(bins, rule, width)


def boxplot_stats(values: pd.Series) -> BoxplotStats | None:
    """Quartis, cercas de Tukey e bigodes; ``None`` quando não há valores."""
    x = values.dropna().astype("float64")
    if x.empty:
        return None
    q1, median, q3 = (quantile(x, p) for p in (0.25, 0.5, 0.75))
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    inside = x[(x >= lower) & (x <= upper)]
    outside = x[(x < lower) | (x > upper)].sort_values()
    note = None
    if iqr == 0:
        note = (
            "O intervalo interquartil é zero: qualquer valor diferente da mediana fica fora "
            "das cercas. Interprete os potenciais valores atípicos com cautela."
        )
    return BoxplotStats(
        q1=q1,
        median=median,
        q3=q3,
        iqr=iqr,
        lower_fence=lower,
        upper_fence=upper,
        whisker_low=float(inside.min()),
        whisker_high=float(inside.max()),
        n_below=int((x < lower).sum()),
        n_above=int((x > upper).sum()),
        note=note,
        outliers=tuple(outside.iloc[:MAX_OUTLIER_POINTS].tolist()),
    )


_GRANULARITY = (
    (62, "D", "dia", "%d/%m/%Y"),
    (5 * 366, "M", "mês", "%m/%Y"),
    (None, "Y", "ano", "%Y"),
)


def time_counts(values: pd.Series) -> TimeCounts | None:
    """Registros por dia (até 62 dias), mês (até 5 anos) ou ano."""
    dates = pd.to_datetime(values.dropna())
    if dates.empty:
        return None
    first, last = dates.min(), dates.max()
    span = (last.normalize() - first.normalize()).days
    _, code, name, label_format = next(
        level for level in _GRANULARITY if level[0] is None or span <= level[0]
    )
    periods = dates.dt.to_period(code)
    full = pd.period_range(periods.min(), periods.max(), freq=code)
    counts = periods.value_counts().reindex(full, fill_value=0)
    starts = full.to_timestamp()
    table = pd.DataFrame(
        {
            "periodo": [start.strftime(label_format) for start in starts],
            "inicio": starts,
            "frequencia": counts.to_numpy(dtype="int64"),
        }
    )
    return TimeCounts(table, name, first, last, span)
