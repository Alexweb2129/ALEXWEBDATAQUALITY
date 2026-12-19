"""Tabelas de frequência (valores-ouro contados à mão)."""

import pandas as pd
import pytest

from alexweb_core.stats import OTHERS_LABEL, frequency_table


def test_nominal_frequencies_exclude_missing():
    # b aparece 2 vezes; a e c, 1 vez cada; 1 ausente → percentuais sobre 4 válidos.
    t = frequency_table(pd.Series(["b", "a", "b", "c", pd.NA], dtype="string"))
    assert (t.n_valid, t.n_missing, t.n_categories) == (4, 1, 3)
    assert t.table["categoria"].tolist() == ["b", "a", "c"]  # empate em ordem alfabética
    assert t.table["frequencia"].tolist() == [2, 1, 1]
    assert t.table["percentual"].tolist() == [0.5, 0.25, 0.25]
    assert t.table["percentual_acumulado"].iloc[-1] == pytest.approx(1.0)
    assert t.modes == ["b"]


def test_booleans_are_labelled():
    t = frequency_table(pd.Series([True, False, True, None], dtype="boolean"))
    assert t.table["categoria"].tolist() == ["verdadeiro", "falso"]
    assert t.n_missing == 1


def test_ordinal_order_and_median_category():
    # ruim 1, regular 1, bom 3, ótimo 1 (n = 6). Acumulado: 1, 2, 5 → passa de 3 em "bom".
    values = pd.Series(["bom", "ruim", "bom", "ótimo", "regular", "bom"], dtype="string")
    t = frequency_table(values, order=("ruim", "regular", "bom", "ótimo"))
    assert t.table["categoria"].tolist() == ["ruim", "regular", "bom", "ótimo"]
    assert t.table["frequencia"].tolist() == [1, 1, 3, 1]
    assert t.median_category == "bom"


def test_ordinal_values_outside_order_are_reported():
    t = frequency_table(pd.Series(["a", "b", "x"], dtype="string"), order=("a", "b"))
    assert t.out_of_order == ("x",)
    assert t.table["categoria"].tolist() == ["a", "b", "x"]


def test_many_categories_are_grouped():
    values = pd.Series([f"c{i:02d}" for i in range(40)], dtype="string")
    t = frequency_table(values, max_categories=10)
    assert len(t.table) == 10
    assert t.table["categoria"].iloc[-1] == OTHERS_LABEL
    assert t.table["frequencia"].iloc[-1] == 31 and t.grouped == 31
    assert t.table["frequencia"].sum() == 40
