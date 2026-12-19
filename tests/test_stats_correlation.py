"""Covariância e correlações: valores-ouro calculados à mão e o quarteto de Anscombe."""

import math

import pandas as pd
import pytest

from alexweb_core.datasets import anscombe_quartet
from alexweb_core.stats import CorrelationMethod, correlation_matrix, pair_stats

X = pd.Series([1, 2, 3, 4, 5], dtype="float64", name="x")
Y = pd.Series([2, 4, 5, 4, 5], dtype="float64", name="y")


def test_pearson_and_covariance_by_hand():
    # x̄ = 3, ȳ = 4; dx = −2 −1 0 1 2; dy = −2 0 1 0 1
    # Σdx·dy = 4 + 0 + 0 + 0 + 2 = 6; Σdx² = 10; Σdy² = 6
    # cov = 6/4 = 1,5; r = 6/√60 = 0,774597
    p = pair_stats(X, Y)
    assert p.n == 5
    assert p.covariance.value == pytest.approx(1.5)
    assert p.pearson.value == pytest.approx(6 / math.sqrt(60))
    assert p.pearson.value == pytest.approx(0.774597, abs=1e-6)


def test_spearman_with_ties_by_hand():
    # postos de y (médios nos empates): 1; 2,5; 4,5; 2,5; 4,5 (média 3)
    # d = −2 −0,5 1,5 −0,5 1,5; Σdx·d = 4 + 0,5 + 0 − 0,5 + 3 = 7; Σd² = 9
    # ρ = 7/√(10·9) = 0,737865
    p = pair_stats(X, Y)
    assert p.spearman.value == pytest.approx(7 / math.sqrt(90))
    assert p.spearman.value == pytest.approx(0.737865, abs=1e-6)


def test_spearman_captures_monotonic_nonlinear():
    x = pd.Series([1, 2, 3, 4, 5, 6], dtype="float64", name="x")
    y = (x**3).rename("y")
    p = pair_stats(x, y)
    assert p.spearman.value == pytest.approx(1.0)
    assert p.pearson.value < 1


def test_perfect_negative():
    p = pair_stats(X, (-2 * X).rename("y"))
    assert p.pearson.value == pytest.approx(-1.0)
    assert p.spearman.value == pytest.approx(-1.0)


def test_pairwise_exclusion_and_n_per_pair():
    data = pd.DataFrame(
        {
            "a": [1, 2, 3, 4, 5, None],
            "b": [2, 4, 5, 4, 5, 7],
            "c": [None, None, 1, 2, 3, 4],
        },
        dtype="float64",
    )
    m = correlation_matrix(data)
    assert m.n.loc["a", "b"] == 5
    assert m.n.loc["a", "c"] == 3
    assert m.n.loc["b", "c"] == 4
    assert m.n.loc["c", "c"] == 4
    # a × b usa só as 5 primeiras linhas: o mesmo par calculado à mão
    assert m.pearson.loc["a", "b"] == pytest.approx(0.774597, abs=1e-6)
    assert m.pearson.loc["b", "a"] == m.pearson.loc["a", "b"]


def test_undefined_for_small_n_and_constant():
    small = pair_stats(pd.Series([1.0, 2.0], name="x"), pd.Series([3.0, 5.0], name="y"))
    assert not small.pearson.applicable
    assert "n = 2" in small.pearson.reason
    assert small.covariance.value == pytest.approx(1.0)  # (−0,5·−1 + 0,5·1)/1

    constant = pair_stats(X, pd.Series([7.0] * 5, name="k"))
    assert not constant.pearson.applicable and not constant.spearman.applicable
    assert "constante" in constant.pearson.reason and "k" in constant.pearson.reason
    assert constant.covariance.value == 0

    m = correlation_matrix(pd.DataFrame({"x": X, "k": [7.0] * 5}))
    assert math.isnan(m.pearson.loc["x", "k"])
    assert math.isnan(m.pearson.loc["k", "k"])
    assert m.pearson.loc["x", "x"] == 1


def test_anscombe_quartet_same_correlation():
    # Anscombe (1973): r = 0,816 (três casas) nos quatro conjuntos, com formas muito
    # diferentes; os valores exatos vão de 0,81624 (II) a 0,81652 (IV)
    m = correlation_matrix(anscombe_quartet())
    for i in range(1, 5):
        assert m.pearson.loc[f"x{i}", f"y{i}"] == pytest.approx(0.8164, abs=3e-4)
    # mas Spearman distingue: no conjunto IV, x tem dez 8 (posto 5,5) e um 19 (posto 11),
    # e o y desse 19 é o maior (posto 11). Desvios dos postos de x: 5 e dez −0,5;
    # Σdx·dy = 5·5 − 0,5·(−5) = 27,5; Σdx² = 27,5; Σdy² = Σ(k − 6)², k = 1…11, = 110
    # ρ = 27,5/√(27,5·110) = √0,25 = 0,5
    assert m.spearman.loc["x4", "y4"] == pytest.approx(0.5, abs=1e-9)
    # covariância amostral de x1 = variância = 11
    assert m.covariance.loc["x1", "x1"] == pytest.approx(11)


def test_ranking_orders_by_absolute_value():
    data = pd.DataFrame({"x": X, "y": Y, "z": -X})
    ranking = correlation_matrix(data).ranking(CorrelationMethod.PEARSON)
    assert ranking.iloc[0]["coeficiente"] == pytest.approx(-1.0)
    assert list(ranking.columns) == ["x", "y", "n", "coeficiente"]
    assert len(ranking) == 3


def test_too_many_columns():
    data = pd.DataFrame({f"c{i}": X for i in range(31)})
    with pytest.raises(ValueError):
        correlation_matrix(data)
