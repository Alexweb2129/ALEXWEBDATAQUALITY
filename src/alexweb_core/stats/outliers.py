"""Detecção de potenciais valores atípicos: IQR, z-score e z-score robusto (MAD).

Convenções (ver `docs/metodologia/outliers.md`):

- **IQR (Tukey)**: atípico fora de [Q1 − k·IQR ; Q3 + k·IQR], com k = 1,5 por padrão e
  quartis do tipo 7. Quando IQR = 0, qualquer valor diferente da mediana fica fora das
  cercas: o resultado vem com um aviso.
- **Z-score**: z = (x − x̄) / s, com o desvio-padrão **amostral**; atípico quando
  |z| > 3. Não se aplica com n ≤ 10, porque nenhum |z| pode passar de (n − 1)/√n
  (para n = 10, 2,85), nem com desvio zero.
- **Z-score robusto** (Iglewicz e Hoaglin, 1993): M = 0,6745·(x − mediana) / MAD, com
  MAD = mediana(|x − mediana|); atípico quando |M| > 3,5. Não se aplica com MAD = 0.

Os métodos apenas **sinalizam** valores: nada é removido nem alterado.
"""

import math
from dataclasses import dataclass, field
from enum import StrEnum

import pandas as pd

from alexweb_core.stats.descriptive import quantile

ROBUST_CONSTANT = 0.6745
"""Quantil 0,75 da normal padrão: torna o MAD comparável ao desvio-padrão."""
MIN_N_ZSCORE = 11


class OutlierMethod(StrEnum):
    IQR = "iqr"
    ZSCORE = "zscore"
    ROBUST = "robusto"

    @property
    def label(self) -> str:
        return _LABELS[self]

    @property
    def default_threshold(self) -> float:
        return _DEFAULT_THRESHOLDS[self]


_LABELS = {
    OutlierMethod.IQR: "Intervalo interquartil (IQR)",
    OutlierMethod.ZSCORE: "Z-score",
    OutlierMethod.ROBUST: "Z-score robusto (MAD)",
}
_DEFAULT_THRESHOLDS = {
    OutlierMethod.IQR: 1.5,
    OutlierMethod.ZSCORE: 3.0,
    OutlierMethod.ROBUST: 3.5,
}


@dataclass(frozen=True)
class OutlierResult:
    """Resultado de um método em uma coluna.

    Attributes:
        n_valid: valores usados (ausentes e não conformes excluídos).
        reason: motivo quando o método não se aplica (então não há limites nem sinais).
        lower, upper: limites; valores fora deles são potenciais valores atípicos.
        center, scale: referência do método (mediana e IQR; média e desvio; mediana e MAD).
        scores: pontuação de cada valor válido (z ou M); vazio no método IQR.
        flagged: valores sinalizados, com o índice original da base, em ordem de posição.
        note: aviso de interpretação (por exemplo, IQR = 0).
    """

    method: OutlierMethod
    threshold: float
    n_valid: int
    reason: str | None = None
    lower: float | None = None
    upper: float | None = None
    center: float | None = None
    scale: float | None = None
    scores: pd.Series = field(default_factory=lambda: pd.Series(dtype="float64"))
    flagged: pd.Series = field(default_factory=lambda: pd.Series(dtype="float64"))
    note: str | None = None

    @property
    def applicable(self) -> bool:
        return self.reason is None

    @property
    def n_flagged(self) -> int:
        return len(self.flagged)

    @property
    def n_below(self) -> int:
        return int((self.flagged < self.lower).sum()) if self.applicable else 0

    @property
    def n_above(self) -> int:
        return int((self.flagged > self.upper).sum()) if self.applicable else 0

    @property
    def share(self) -> float:
        return self.n_flagged / self.n_valid if self.n_valid else 0.0


def check_threshold(method: OutlierMethod, threshold: float) -> str | None:
    """Mensagem de erro para um limiar inválido; ``None`` quando ele é aceitável."""
    if not math.isfinite(threshold) or threshold <= 0:
        return "O limiar deve ser um número maior que zero."
    if threshold > 100:
        return "O limiar deve ser no máximo 100."
    return None


def detect_outliers(
    values: pd.Series, method: OutlierMethod, threshold: float | None = None
) -> OutlierResult:
    """Aplica um método a uma coluna numérica já convertida (ausentes como ``NaN``)."""
    k = method.default_threshold if threshold is None else float(threshold)
    error = check_threshold(method, k)
    if error:
        raise ValueError(error)
    x = values.dropna().astype("float64")
    n = len(x)
    if n == 0:
        return OutlierResult(method, k, 0, reason="sem valores válidos")
    if method is OutlierMethod.IQR:
        return _iqr(x, k)
    if method is OutlierMethod.ZSCORE:
        return _zscore(x, k)
    return _robust(x, k)


def _result(method, k, x, lower, upper, center, scale, scores=None, note=None) -> OutlierResult:
    flagged = x[(x < lower) | (x > upper)]
    return OutlierResult(
        method=method,
        threshold=k,
        n_valid=len(x),
        lower=lower,
        upper=upper,
        center=center,
        scale=scale,
        scores=scores if scores is not None else pd.Series(dtype="float64"),
        flagged=flagged,
        note=note,
    )


def _iqr(x: pd.Series, k: float) -> OutlierResult:
    q1, median, q3 = (quantile(x, p) for p in (0.25, 0.5, 0.75))
    iqr = q3 - q1
    note = None
    if iqr == 0:
        note = (
            "O intervalo interquartil é zero: qualquer valor diferente da mediana fica fora "
            "dos limites. Interprete com cautela ou compare com outro método."
        )
    return _result(OutlierMethod.IQR, k, x, q1 - k * iqr, q3 + k * iqr, median, iqr, note=note)


def max_abs_zscore(n: int) -> float:
    """Maior |z| possível em uma amostra de tamanho n: (n − 1)/√n (Shiffler, 1988)."""
    return (n - 1) / math.sqrt(n) if n > 0 else 0.0


def _max_z_text(n: int) -> str:
    return f"{max_abs_zscore(n):.2f}".replace(".", ",")


def _zscore(x: pd.Series, k: float) -> OutlierResult:
    n = len(x)
    if n < MIN_N_ZSCORE:
        return OutlierResult(
            OutlierMethod.ZSCORE,
            k,
            n,
            reason=(
                f"exige ao menos {MIN_N_ZSCORE} valores (n = {n}): com poucos valores, "
                f"nenhum |z| passa de {_max_z_text(n)}"
            ),
        )
    mean, std = float(x.mean()), float(x.std(ddof=1))
    if std == 0:
        return OutlierResult(
            OutlierMethod.ZSCORE, k, n, reason="todos os valores são iguais (desvio zero)"
        )
    scores = (x - mean) / std
    note = None
    if max_abs_zscore(n) <= k:
        note = (
            f"Com n = {n}, nenhum |z| pode passar de {_max_z_text(n)}: "
            "o limiar escolhido não pode ser atingido."
        )
    return _result(
        OutlierMethod.ZSCORE, k, x, mean - k * std, mean + k * std, mean, std, scores, note
    )


def _robust(x: pd.Series, k: float) -> OutlierResult:
    median = quantile(x, 0.5)
    mad = quantile((x - median).abs(), 0.5)
    if mad == 0:
        return OutlierResult(
            OutlierMethod.ROBUST,
            k,
            len(x),
            reason=(
                "a mediana dos desvios absolutos (MAD) é zero: mais da metade dos valores é "
                "igual à mediana"
            ),
        )
    scores = ROBUST_CONSTANT * (x - median) / mad
    half_width = k * mad / ROBUST_CONSTANT
    return _result(
        OutlierMethod.ROBUST, k, x, median - half_width, median + half_width, median, mad, scores
    )


def compare_methods(
    values: pd.Series, thresholds: dict[OutlierMethod, float] | None = None
) -> list[OutlierResult]:
    """Os três métodos na mesma coluna, na ordem IQR, z-score e robusto."""
    thresholds = thresholds or {}
    return [detect_outliers(values, m, thresholds.get(m)) for m in OutlierMethod]


def outlier_overview(
    data: pd.DataFrame, thresholds: dict[OutlierMethod, float] | None = None
) -> pd.DataFrame:
    """Uma linha por coluna numérica: n válido e potenciais atípicos por método.

    Colunas: ``coluna``, ``n_valido`` e, para cada método, a contagem (``None`` quando o
    método não se aplica).
    """
    rows = []
    for name in data.columns:
        results = compare_methods(data[name], thresholds)
        row = {"coluna": name, "n_valido": results[0].n_valid}
        for r in results:
            row[r.method.value] = r.n_flagged if r.applicable else None
        rows.append(row)
    columns = ["coluna", "n_valido", *(m.value for m in OutlierMethod)]
    return pd.DataFrame(rows, columns=columns)
