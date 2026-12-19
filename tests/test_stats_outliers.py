"""Potenciais valores atípicos: valores-ouro calculados à mão."""

import math

import pandas as pd
import pytest

from alexweb_core.stats import (
    OutlierMethod,
    boxplot_stats,
    check_threshold,
    compare_methods,
    detect_outliers,
    max_abs_zscore,
    outlier_overview,
)

# Base A = 2, 4, 4, 4, 5, 5, 7, 9 (a mesma da estatística descritiva).
BASE_A = pd.Series([2, 4, 4, 4, 5, 5, 7, 9], dtype="float64")


def test_iqr_tukey_fences():
    # Q1: h = 7·0,25 = 1,75 → 4 + 0,75·(4 − 4) = 4
    # Q3: h = 7·0,75 = 5,25 → 5 + 0,25·(7 − 5) = 5,5
    # IQR = 1,5; limites 4 − 2,25 = 1,75 e 5,5 + 2,25 = 7,75 → só o 9 fica fora
    r = detect_outliers(BASE_A, OutlierMethod.IQR)
    assert (r.lower, r.upper, r.scale) == (1.75, 7.75, 1.5)
    assert r.flagged.tolist() == [9.0]
    assert r.flagged.index.tolist() == [7]  # índice original preservado
    assert (r.n_below, r.n_above) == (0, 1)
    assert r.note is None


def test_iqr_agrees_with_boxplot():
    r = detect_outliers(BASE_A, OutlierMethod.IQR)
    b = boxplot_stats(BASE_A)
    assert (r.lower, r.upper) == (b.lower_fence, b.upper_fence)
    assert r.n_flagged == b.n_below + b.n_above


def test_iqr_custom_threshold():
    # k = 3: limites 4 − 4,5 = −0,5 e 5,5 + 4,5 = 10 → nenhum valor fora
    r = detect_outliers(BASE_A, OutlierMethod.IQR, 3)
    assert (r.lower, r.upper) == (-0.5, 10.0)
    assert r.n_flagged == 0


def test_iqr_zero_warns():
    r = detect_outliers(pd.Series([5, 5, 5, 5, 5, 9.0]), OutlierMethod.IQR)
    assert r.scale == 0
    assert r.flagged.tolist() == [9.0]
    assert "zero" in r.note


def test_robust_zscore():
    # mediana 4,5; |x − 4,5| = 2,5 0,5 0,5 0,5 0,5 0,5 2,5 4,5 → MAD = 0,5
    # M(9) = 0,6745·4,5/0,5 = 6,0705 > 3,5; M(2) = M(7) = ±3,3725 (dentro)
    r = detect_outliers(BASE_A, OutlierMethod.ROBUST)
    assert (r.center, r.scale) == (4.5, 0.5)
    assert r.scores.iloc[-1] == pytest.approx(6.0705)
    assert r.scores.iloc[0] == pytest.approx(-3.3725)
    assert r.flagged.tolist() == [9.0]
    # limites: 4,5 ± 3,5·0,5/0,6745 = 4,5 ± 2,59451
    assert r.lower == pytest.approx(1.905486, abs=1e-6)
    assert r.upper == pytest.approx(7.094514, abs=1e-6)


def test_robust_not_applicable_when_mad_zero():
    r = detect_outliers(pd.Series([5, 5, 5, 5, 9.0]), OutlierMethod.ROBUST)
    assert not r.applicable
    assert "MAD" in r.reason
    assert r.n_flagged == 0


def test_zscore_sample_std():
    # onze 1 e um 13: média 2; Σ(x − x̄)² = 11·1 + 121 = 132; s² = 132/11 = 12
    # z(13) = 11/√12 = 3,1754 > 3; z(1) = −1/√12 = −0,2887
    values = pd.Series([1.0] * 11 + [13.0])
    r = detect_outliers(values, OutlierMethod.ZSCORE)
    assert r.center == 2
    assert r.scale == pytest.approx(math.sqrt(12))
    assert r.scores.iloc[-1] == pytest.approx(3.1754, abs=1e-4)
    assert r.scores.iloc[0] == pytest.approx(-0.2887, abs=1e-4)
    assert r.flagged.tolist() == [13.0]


def test_zscore_not_applicable_small_n_or_zero_std():
    r = detect_outliers(BASE_A, OutlierMethod.ZSCORE)
    assert not r.applicable
    assert "n = 8" in r.reason and "2,47" in r.reason  # 7/√8 = 2,4749
    r = detect_outliers(pd.Series([3.0] * 12), OutlierMethod.ZSCORE)
    assert "desvio zero" in r.reason


def test_max_abs_zscore_bound():
    # (n − 1)/√n: n = 10 → 9/√10 = 2,846 (< 3, por isso n ≤ 10 não se aplica)
    assert max_abs_zscore(10) == pytest.approx(2.846, abs=1e-3)
    assert max_abs_zscore(12) == pytest.approx(3.1754, abs=1e-4)


def test_zscore_unreachable_threshold_note():
    values = pd.Series([1.0] * 11 + [13.0])
    r = detect_outliers(values, OutlierMethod.ZSCORE, 3.5)
    assert r.n_flagged == 0
    assert "não pode ser atingido" in r.note


def test_missing_values_excluded():
    values = pd.Series([2, None, 4, 4, 4, 5, 5, 7, 9, None], dtype="float64")
    r = detect_outliers(values, OutlierMethod.IQR)
    assert r.n_valid == 8
    assert r.flagged.index.tolist() == [8]


def test_empty_column():
    r = detect_outliers(pd.Series([None, None], dtype="float64"), OutlierMethod.IQR)
    assert r.reason == "sem valores válidos"


def test_invalid_threshold():
    assert check_threshold(OutlierMethod.IQR, 0) is not None
    assert check_threshold(OutlierMethod.IQR, float("nan")) is not None
    assert check_threshold(OutlierMethod.IQR, 1.5) is None
    with pytest.raises(ValueError):
        detect_outliers(BASE_A, OutlierMethod.IQR, -1)


def test_nothing_is_removed():
    values = BASE_A.copy()
    compare_methods(values)
    pd.testing.assert_series_equal(values, BASE_A)


def test_overview():
    data = pd.DataFrame({"a": BASE_A, "b": pd.Series([5, 5, 5, 5, 5, 5, 5, 9.0])})
    table = outlier_overview(data).set_index("coluna")
    assert table.loc["a", "iqr"] == 1
    assert table.loc["a", "robusto"] == 1
    assert pd.isna(table.loc["a", "zscore"])  # n = 8
    assert pd.isna(table.loc["b", "robusto"])  # MAD = 0
