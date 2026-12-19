"""Histograma, boxplot e contagens temporais (valores-ouro calculados à mão)."""

import pandas as pd
import pytest

from alexweb_core.stats import boxplot_stats, histogram, time_counts

A = pd.Series([2, 4, 4, 4, 5, 5, 7, 9], dtype="float64")


def test_boxplot_dataset_a():
    # Q1 = 4, Q3 = 5,5, IQR = 1,5 → cercas 4 − 2,25 = 1,75 e 5,5 + 2,25 = 7,75.
    # 9 fica acima; o bigode superior vai até 7 e o inferior até 2.
    b = boxplot_stats(A)
    assert (b.q1, b.median, b.q3, b.iqr) == (4, 4.5, 5.5, 1.5)
    assert (b.lower_fence, b.upper_fence) == (1.75, 7.75)
    assert (b.whisker_low, b.whisker_high) == (2, 7)
    assert (b.n_below, b.n_above) == (0, 1)
    assert b.note is None
    assert b.outliers == (9.0,)


def test_boxplot_iqr_zero_has_note():
    b = boxplot_stats(pd.Series([1.0] * 9 + [2.0]))
    assert b.iqr == 0 and b.n_above == 1 and b.note


def test_integer_histogram_one_bar_per_value():
    # [1, 1, 2, 3, 3, 3] → barras centradas em 1, 2 e 3 com 2, 1 e 3 valores.
    h = histogram(pd.Series([1, 1, 2, 3, 3, 3]), integer=True)
    assert h.bins["frequencia"].tolist() == [2, 1, 3]
    assert h.bins["inicio"].tolist() == [0.5, 1.5, 2.5]
    assert h.width == 1


def test_freedman_diaconis():
    # x = 0..99: Q1 = 24,75, Q3 = 74,25, IQR = 49,5; h = 2·49,5/100^(1/3) ≈ 21,33;
    # amplitude 99 → ⌈99/21,33⌉ = 5 intervalos.
    x = pd.Series(range(100), dtype="float64")
    h = histogram(x)
    assert h.rule == "Freedman–Diaconis"
    assert h.width == pytest.approx(2 * 49.5 / 100 ** (1 / 3))
    assert len(h.bins) == 5
    assert h.bins["frequencia"].sum() == 100


def test_sturges_when_iqr_is_zero():
    # dez zeros e um 5: IQR = 0 → Sturges, k = ⌈log₂ 11⌉ + 1 = 5, largura 1.
    h = histogram(pd.Series([0.0] * 10 + [5.0]))
    assert h.rule.startswith("Sturges")
    assert h.bins["frequencia"].tolist() == [10, 0, 0, 0, 1]


def test_histogram_bins_are_limited():
    x = pd.Series([0.0, 1.0, 2.0, 3.0] * 10 + [1e6])
    h = histogram(x)
    assert len(h.bins) == 60 and "limitado" in h.rule
    assert h.bins["frequencia"].sum() == 41


def test_histogram_empty_and_constant():
    assert histogram(pd.Series([], dtype="float64")) is None
    h = histogram(pd.Series([4.0, 4.0]))
    assert h.bins["frequencia"].tolist() == [2]


def test_time_counts_by_month_include_empty_months():
    dates = pd.Series(pd.to_datetime(["2024-01-15", "2024-01-20", "2024-04-02"]))
    t = time_counts(dates)
    assert t.granularity == "mês"
    assert t.counts["periodo"].tolist() == ["01/2024", "02/2024", "03/2024", "04/2024"]
    assert t.counts["frequencia"].tolist() == [2, 0, 0, 1]


def test_time_counts_by_day_and_year():
    days = time_counts(pd.Series(pd.to_datetime(["2024-03-01", "2024-03-03"])))
    assert days.granularity == "dia" and days.counts["frequencia"].tolist() == [1, 0, 1]
    years = time_counts(pd.Series(pd.to_datetime(["2015-06-01", "2024-01-01"])))
    assert years.granularity == "ano" and len(years.counts) == 10
