"""Medidas descritivas com valores-ouro calculados à mão.

Base A = [2, 4, 4, 4, 5, 5, 7, 9] (n = 8, soma 40):
- média = 40/8 = 5
- desvios: −3, −1, −1, −1, 0, 0, 2, 4
- soma dos quadrados = 9+1+1+1+0+0+4+16 = 32
  variância amostral = 32/7; populacional = 32/8 = 4 (desvio-padrão 2)
- mediana = (4 + 5)/2 = 4,5
- quantis tipo 7, posição h = (n−1)·p = 7p sobre os valores ordenados (base 0):
  Q1: h = 1,75 → 4 + 0,75·(4−4) = 4
  Q3: h = 5,25 → 5 + 0,25·(7−5) = 5,5
  P10: h = 0,7 → 2 + 0,7·(4−2) = 3,4
  P90: h = 6,3 → 7 + 0,3·(9−7) = 7,6
  (iguais a QUARTIL.INC e PERCENTIL.INC do Excel)
- m2 = 4; m3 = (−27−1−1−1+0+0+8+64)/8 = 42/8 = 5,25; m4 = (81+1+1+1+0+0+16+256)/8 = 44,5
- g1 = 5,25 / 4^1,5 = 0,65625;  G1 = √(8·7)/6 · g1
- g2 = 44,5/16 − 3 = −0,21875;  G2 = 7/(6·5) · (9·g2 + 6) = 7/30 · 4,03125 = 0,940625
- moda = 4 (3 vezes)
"""

import math

import pandas as pd
import pytest

from alexweb_core.stats import describe_numeric, kurtosis_g2, quantile, skewness_g1

A = pd.Series([2, 4, 4, 4, 5, 5, 7, 9], dtype="Int64")


def test_golden_dataset_a():
    s = describe_numeric(A)
    assert s.n_valid == 8 and s.n_missing == 0
    assert s.mean.value == 5
    assert s.median.value == 4.5
    assert s.minimum.value == 2 and s.maximum.value == 9 and s.range.value == 7
    assert s.variance.value == pytest.approx(32 / 7, abs=1e-9)
    assert s.std.value == pytest.approx(math.sqrt(32 / 7), abs=1e-9)
    assert s.variance_population.value == pytest.approx(4, abs=1e-9)
    assert s.std_population.value == pytest.approx(2, abs=1e-9)
    assert s.cv.value == pytest.approx(math.sqrt(32 / 7) / 5, abs=1e-9)
    assert s.q1.value == 4 and s.q3.value == 5.5 and s.iqr.value == 1.5
    assert s.percentiles[10].value == pytest.approx(3.4, abs=1e-9)
    assert s.percentiles[90].value == pytest.approx(7.6, abs=1e-9)
    assert s.percentiles[50].value == 4.5
    assert s.skewness.value == pytest.approx(0.65625 * math.sqrt(56) / 6, abs=1e-9)
    assert s.kurtosis.value == pytest.approx(0.940625, abs=1e-9)
    assert s.modes == (4,) and s.mode_count == 3


def test_missing_and_nonconforming_are_counted_separately():
    # 2 ausentes no total: 1 era vazio na origem e 1 era texto não conforme.
    values = pd.Series([1.0, None, 3.0, None], dtype="Float64")
    s = describe_numeric(values, n_nonconforming=1)
    assert (s.n_valid, s.n_missing, s.n_nonconforming) == (2, 1, 1)
    assert s.mean.value == 2


def test_not_applicable_with_reasons():
    one = describe_numeric(pd.Series([7.0]))
    assert not one.variance.applicable and "2 valores" in one.variance.reason
    assert not one.skewness.applicable and "3 valores" in one.skewness.reason
    assert not one.kurtosis.applicable and "4 valores" in one.kurtosis.reason

    constant = pd.Series([3.0] * 5)
    assert not skewness_g1(constant).applicable
    assert "variância zero" in kurtosis_g2(constant).reason

    empty = describe_numeric(pd.Series([None, None], dtype="Float64"))
    assert empty.n_valid == 0 and not empty.mean.applicable


def test_cv_requires_positive_values():
    s = describe_numeric(pd.Series([-1.0, 2.0, 3.0]))
    assert not s.cv.applicable
    assert s.cv.reason


def test_modes_all_and_none():
    multi = describe_numeric(pd.Series([1, 1, 2, 2, 3]))
    assert multi.modes == (1, 2) and multi.mode_count == 2
    unique = describe_numeric(pd.Series([1, 2, 3]))
    assert unique.modes == () and "sem moda" in unique.mode_note


def test_quantile_type_7_matches_excel():
    # QUARTIL.INC({1;2;3;4};1) = 1,75 e QUARTIL.INC({1;2;3;4};3) = 3,25
    x = pd.Series([1.0, 2.0, 3.0, 4.0])
    assert quantile(x, 0.25) == 1.75
    assert quantile(x, 0.75) == 3.25
