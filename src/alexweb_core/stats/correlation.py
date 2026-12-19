"""Covariância e correlações de Pearson e Spearman entre variáveis quantitativas.

Convenções (ver `docs/metodologia/correlacao.md`):

- **exclusão par a par**: cada par usa as linhas em que as duas colunas têm valor válido;
  o n de cada par é informado;
- covariância **amostral** (divisor n − 1);
- Pearson: r = Σ(x − x̄)(y − ȳ) / √(Σ(x − x̄)² · Σ(y − ȳ)²);
- Spearman: Pearson aplicado aos postos, com postos médios nos empates;
- "indefinida" quando o par tem menos de 3 linhas ou uma das colunas é constante nas
  linhas do par.

Correlação mede associação, não causalidade, e Pearson só capta relações lineares.
"""

import math
from dataclasses import dataclass
from enum import StrEnum
from itertools import combinations

import pandas as pd

from alexweb_core.stats.descriptive import Measure

MIN_PAIR_N = 3
MAX_MATRIX_COLUMNS = 30


class CorrelationMethod(StrEnum):
    PEARSON = "pearson"
    SPEARMAN = "spearman"

    @property
    def label(self) -> str:
        return "Pearson" if self is CorrelationMethod.PEARSON else "Spearman"


@dataclass(frozen=True)
class PairStats:
    """Medidas de associação entre duas colunas, com o n do par."""

    x: str
    y: str
    n: int
    covariance: Measure
    pearson: Measure
    spearman: Measure

    def coefficient(self, method: CorrelationMethod) -> Measure:
        return self.pearson if method is CorrelationMethod.PEARSON else self.spearman


@dataclass(frozen=True)
class CorrelationMatrix:
    """Matrizes quadradas indexadas pelos nomes das colunas.

    Attributes:
        pearson, spearman, covariance: valores (``NaN`` quando indefinidos).
        n: linhas válidas de cada par (na diagonal, o n válido da coluna).
        pairs: medidas de cada par (sem repetição), na ordem das colunas.
    """

    columns: tuple[str, ...]
    pearson: pd.DataFrame
    spearman: pd.DataFrame
    covariance: pd.DataFrame
    n: pd.DataFrame
    pairs: tuple[PairStats, ...]

    def matrix(self, method: CorrelationMethod) -> pd.DataFrame:
        return self.pearson if method is CorrelationMethod.PEARSON else self.spearman

    def ranking(self, method: CorrelationMethod) -> pd.DataFrame:
        """Pares definidos, do maior para o menor coeficiente em valor absoluto."""
        rows = [
            {"x": p.x, "y": p.y, "n": p.n, "coeficiente": p.coefficient(method).value}
            for p in self.pairs
            if p.coefficient(method).applicable
        ]
        frame = pd.DataFrame(rows, columns=["x", "y", "n", "coeficiente"])
        order = frame["coeficiente"].abs().sort_values(ascending=False, kind="stable").index
        return frame.loc[order].reset_index(drop=True)


def _pearson(x: pd.Series, y: pd.Series) -> float:
    dx, dy = x - x.mean(), y - y.mean()
    value = float((dx * dy).sum() / math.sqrt(float((dx**2).sum()) * float((dy**2).sum())))
    return max(-1.0, min(1.0, value))  # arredondamento não passa de ±1


def pair_stats(x: pd.Series, y: pd.Series) -> PairStats:
    """Covariância, Pearson e Spearman de duas colunas numéricas (ausentes como ``NaN``)."""
    both = pd.DataFrame({"x": x, "y": y}).dropna().astype("float64")
    n = len(both)
    name_x, name_y = str(x.name), str(y.name)
    if n < 2:
        reason = f"exige ao menos {MIN_PAIR_N} linhas com as duas colunas preenchidas (n = {n})"
        none = Measure.not_applicable(reason)
        return PairStats(name_x, name_y, n, none, none, none)
    a, b = both["x"], both["y"]
    covariance = Measure(float(((a - a.mean()) * (b - b.mean())).sum() / (n - 1)))
    if n < MIN_PAIR_N:
        reason = f"exige ao menos {MIN_PAIR_N} linhas com as duas colunas preenchidas (n = {n})"
        none = Measure.not_applicable(reason)
        return PairStats(name_x, name_y, n, covariance, none, none)
    constant = [name for name, s in ((name_x, a), (name_y, b)) if s.nunique() == 1]
    if constant:
        reason = "coluna constante nas linhas do par: " + ", ".join(constant)
        none = Measure.not_applicable(reason)
        return PairStats(name_x, name_y, n, covariance, none, none)
    pearson = Measure(_pearson(a, b))
    spearman = Measure(_pearson(a.rank(method="average"), b.rank(method="average")))
    return PairStats(name_x, name_y, n, covariance, pearson, spearman)


def correlation_matrix(data: pd.DataFrame) -> CorrelationMatrix:
    """Matrizes de todas as colunas numéricas de ``data`` (até 30 colunas)."""
    columns = tuple(str(c) for c in data.columns)
    if len(columns) > MAX_MATRIX_COLUMNS:
        raise ValueError(
            f"A matriz aceita até {MAX_MATRIX_COLUMNS} colunas ({len(columns)} informadas)."
        )
    frames = {
        key: pd.DataFrame(math.nan, index=list(columns), columns=list(columns))
        for key in ("pearson", "spearman", "covariance")
    }
    counts = pd.DataFrame(0, index=list(columns), columns=list(columns), dtype="int64")
    pairs = []
    for name in columns:
        x = data[name].dropna().astype("float64")
        counts.loc[name, name] = len(x)
        if len(x) >= 2:
            frames["covariance"].loc[name, name] = float(x.var(ddof=1))
        if len(x) >= MIN_PAIR_N and x.nunique() > 1:
            frames["pearson"].loc[name, name] = frames["spearman"].loc[name, name] = 1.0
    for a, b in combinations(columns, 2):
        stats = pair_stats(data[a].rename(a), data[b].rename(b))
        pairs.append(stats)
        counts.loc[a, b] = counts.loc[b, a] = stats.n
        for key, measure in (
            ("pearson", stats.pearson),
            ("spearman", stats.spearman),
            ("covariance", stats.covariance),
        ):
            if measure.applicable:
                frames[key].loc[a, b] = frames[key].loc[b, a] = measure.value
    return CorrelationMatrix(
        columns=columns,
        pearson=frames["pearson"],
        spearman=frames["spearman"],
        covariance=frames["covariance"],
        n=counts,
        pairs=tuple(pairs),
    )
