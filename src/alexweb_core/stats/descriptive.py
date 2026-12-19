"""Estatística descritiva de variáveis quantitativas.

Convenções (ver `docs/metodologia/estatistica.md` e o quadro em `docs/roteiro.md`):

- ausentes e valores não conformes com o tipo são excluídos; o n válido é informado;
- variância e desvio padrão **amostrais** (divisor n − 1) como padrão; os populacionais
  (divisor n) também são calculados;
- quartis e percentis por interpolação linear (Hyndman–Fan tipo 7), equivalente a
  ``QUARTIL.INC`` e ``PERCENTIL.INC`` do Excel;
- assimetria de Fisher–Pearson ajustada (G1, igual a ``DISTORÇÃO`` do Excel), n ≥ 3;
- curtose de excesso ajustada (G2, igual a ``CURT`` do Excel; normal = 0), n ≥ 4;
- coeficiente de variação (desvio amostral / média) só quando todos os valores são
  positivos;
- todas as modas; "sem moda" quando nenhum valor se repete.

Quando uma medida não se aplica, o resultado traz o motivo em vez de um número.
"""

import math
from dataclasses import dataclass, field

import pandas as pd

PERCENTILES = (5, 10, 25, 50, 75, 90, 95)
MAX_MODES = 10


@dataclass(frozen=True)
class Measure:
    """Valor de uma medida ou o motivo pelo qual ela não se aplica."""

    value: float | None
    reason: str | None = None

    @property
    def applicable(self) -> bool:
        return self.value is not None

    @classmethod
    def not_applicable(cls, reason: str) -> "Measure":
        return cls(None, reason)


@dataclass(frozen=True)
class NumericSummary:
    """Medidas de uma variável quantitativa.

    Attributes:
        n_valid: valores usados nos cálculos.
        n_missing: valores ausentes na origem.
        n_nonconforming: valores preenchidos, mas incompatíveis com o tipo numérico.
        modes: modas (até 10) e ``mode_count``, a frequência de cada uma.
        mode_note: explicação quando não há moda ou há modas omitidas.
    """

    n_valid: int
    n_missing: int
    n_nonconforming: int
    mean: Measure
    median: Measure
    minimum: Measure
    maximum: Measure
    range: Measure
    variance: Measure
    std: Measure
    variance_population: Measure
    std_population: Measure
    cv: Measure
    q1: Measure
    q3: Measure
    iqr: Measure
    skewness: Measure
    kurtosis: Measure
    percentiles: dict[int, Measure] = field(default_factory=dict)
    modes: tuple[float, ...] = ()
    mode_count: int = 0
    mode_note: str | None = None


def _clean(values: pd.Series) -> pd.Series:
    return values.dropna().astype("float64")


def quantile(values: pd.Series, p: float) -> float:
    """Quantil por interpolação linear (Hyndman–Fan tipo 7).

    Posição h = (n − 1)·p, contada a partir de 0 nos valores ordenados; o quantil é
    x[⌊h⌋] + (h − ⌊h⌋)·(x[⌊h⌋ + 1] − x[⌊h⌋]).
    """
    return float(values.quantile(p, interpolation="linear"))


def central_moments(values: pd.Series) -> tuple[float, float, float]:
    """Momentos centrais m2, m3 e m4 (divisor n)."""
    deviations = values - values.mean()
    return (
        float((deviations**2).mean()),
        float((deviations**3).mean()),
        float((deviations**4).mean()),
    )


def skewness_g1(values: pd.Series) -> Measure:
    """Assimetria ajustada: G1 = √(n(n−1)) / (n−2) · m3 / m2^(3/2)."""
    n = len(values)
    if n < 3:
        return Measure.not_applicable(f"exige ao menos 3 valores (n = {n})")
    m2, m3, _ = central_moments(values)
    if m2 == 0:
        return Measure.not_applicable("todos os valores são iguais (variância zero)")
    return Measure(math.sqrt(n * (n - 1)) / (n - 2) * m3 / m2**1.5)


def kurtosis_g2(values: pd.Series) -> Measure:
    """Curtose de excesso ajustada: G2 = (n−1)/((n−2)(n−3)) · [(n+1)·(m4/m2² − 3) + 6]."""
    n = len(values)
    if n < 4:
        return Measure.not_applicable(f"exige ao menos 4 valores (n = {n})")
    m2, _, m4 = central_moments(values)
    if m2 == 0:
        return Measure.not_applicable("todos os valores são iguais (variância zero)")
    g2 = m4 / m2**2 - 3
    return Measure((n - 1) / ((n - 2) * (n - 3)) * ((n + 1) * g2 + 6))


def modes(values: pd.Series) -> tuple[tuple[float, ...], int, str | None]:
    """Todas as modas, sua frequência e, quando for o caso, uma explicação."""
    if values.empty:
        return (), 0, "sem valores válidos"
    counts = values.value_counts()
    top = int(counts.max())
    if top == 1:
        return (), 1, "sem moda: nenhum valor se repete"
    found = sorted(counts[counts == top].index.tolist())
    note = None
    if len(found) > MAX_MODES:
        note = f"{len(found)} modas; exibidas as {MAX_MODES} menores"
    return tuple(found[:MAX_MODES]), top, note


def describe_numeric(values: pd.Series, n_nonconforming: int = 0) -> NumericSummary:
    """Calcula as medidas descritivas de uma coluna numérica (já convertida)."""
    n_missing = int(values.isna().sum()) - n_nonconforming
    x = _clean(values)
    n = len(x)
    if n == 0:
        none = Measure.not_applicable("sem valores válidos")
        return NumericSummary(
            0, n_missing, n_nonconforming, *([none] * 15),
            percentiles={p: none for p in PERCENTILES},
            mode_note="sem valores válidos",
        )  # fmt: skip

    mean = float(x.mean())
    q1, q3 = quantile(x, 0.25), quantile(x, 0.75)
    if n >= 2:
        variance = Measure(float(x.var(ddof=1)))
        std = Measure(math.sqrt(variance.value))
    else:
        variance = std = Measure.not_applicable("exige ao menos 2 valores (n = 1)")
    variance_population = float(x.var(ddof=0))

    if (x <= 0).any():
        cv = Measure.not_applicable("só se aplica quando todos os valores são positivos")
    elif not std.applicable:
        cv = std
    else:
        cv = Measure(std.value / mean)

    found_modes, mode_count, mode_note = modes(x)
    return NumericSummary(
        n_valid=n,
        n_missing=n_missing,
        n_nonconforming=n_nonconforming,
        mean=Measure(mean),
        median=Measure(quantile(x, 0.5)),
        minimum=Measure(float(x.min())),
        maximum=Measure(float(x.max())),
        range=Measure(float(x.max() - x.min())),
        variance=variance,
        std=std,
        variance_population=Measure(variance_population),
        std_population=Measure(math.sqrt(variance_population)),
        cv=cv,
        q1=Measure(q1),
        q3=Measure(q3),
        iqr=Measure(q3 - q1),
        skewness=skewness_g1(x),
        kurtosis=kurtosis_g2(x),
        percentiles={p: Measure(quantile(x, p / 100)) for p in PERCENTILES},
        modes=found_modes,
        mode_count=mode_count,
        mode_note=mode_note,
    )
