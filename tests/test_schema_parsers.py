"""Interpretação de números, datas e valores lógicos (valores esperados escritos à mão)."""

import datetime as dt

import pandas as pd
import pytest

from alexweb_core.schema import DateOrder, NumberFormat
from alexweb_core.schema.parsers import (
    boolean_family,
    date_order_evidence,
    decimal_part_mask,
    parse_booleans,
    parse_dates,
    parse_number,
    parse_numbers,
    strip_unit,
)

BR, INTL = NumberFormat.BR, NumberFormat.INTL


def s(*values: str) -> pd.Series:
    return pd.Series(values, dtype="string")


@pytest.mark.parametrize(
    ("text", "fmt", "expected"),
    [
        ("1.234,56", BR, 1234.56),
        ("1234,56", BR, 1234.56),
        ("1.234.567", BR, 1234567),
        ("-0,5", BR, -0.5),
        ("R$ 1.234,56", BR, 1234.56),
        ("-R$ 10,00", BR, -10.0),
        ("12,5%", BR, 12.5),
        ("007", BR, 7),
        ("1,234.56", INTL, 1234.56),
        ("1234.56", INTL, 1234.56),
        ("1.5e3", INTL, 1500.0),
        ("12345678901234567890", INTL, 12345678901234567890),
    ],
)
def test_parse_number_accepts(text, fmt, expected):
    result = parse_number(text, fmt)
    assert result == expected
    assert type(result) is type(expected)


@pytest.mark.parametrize(
    ("text", "fmt"),
    [
        ("1.234,56", INTL),
        ("1,234.56", BR),
        ("12.34", BR),  # ponto no lugar da vírgula decimal: o grupo de milhar exige 3 dígitos
        ("1.2345", BR),
        ("1,23,456", INTL),
        ("abc", BR),
        ("", BR),
        ("1 234", BR),
        ("R$", BR),
    ],
)
def test_parse_number_rejects(text, fmt):
    assert parse_number(text, fmt) is None


def test_parse_numbers_matches_scalar_version():
    texts = ["1.234,56", "R$ 9,90", "12,5%", "x", "007", "1,5e3", "  42  "]
    vector = parse_numbers(s(*texts), BR).tolist()
    assert vector == [parse_number(t, BR) for t in texts]
    assert vector == [1234.56, 9.9, 12.5, None, 7, None, 42]


def test_strip_unit_and_decimal_mask():
    assert strip_unit(" R$ 1,00 ") == ("1,00", "R$")
    assert strip_unit("5 %") == ("5", "%")
    assert strip_unit("10") == ("10", None)
    assert decimal_part_mask(s("1,5", "1.000", "R$ 2,00"), BR).tolist() == [True, False, True]
    assert decimal_part_mask(s("1.5", "1,000", "2e3"), INTL).tolist() == [True, False, True]


def test_parse_dates_local_and_iso():
    values = s("15/03/2024", "2024-03-15", "15-03-2024 10:30", "15.03.2024", "31/02/2024", "abc")
    parsed = parse_dates(values, DateOrder.DMY)
    assert parsed.iloc[0] == pd.Timestamp(2024, 3, 15)
    assert parsed.iloc[1] == pd.Timestamp(2024, 3, 15)
    assert parsed.iloc[2] == pd.Timestamp(2024, 3, 15, 10, 30)
    assert parsed.iloc[3] == pd.Timestamp(2024, 3, 15)
    assert pd.isna(parsed.iloc[4])  # 31 de fevereiro não existe
    assert pd.isna(parsed.iloc[5])


def test_parse_dates_respects_order():
    values = s("03/04/2024")
    assert parse_dates(values, DateOrder.DMY).iloc[0].date() == dt.date(2024, 4, 3)
    assert parse_dates(values, DateOrder.MDY).iloc[0].date() == dt.date(2024, 3, 4)
    assert pd.isna(parse_dates(s("15/03/2024"), DateOrder.MDY).iloc[0])


def test_date_order_evidence():
    assert date_order_evidence(s("03/04/2024", "05/06/2024")) == (True, False, False)
    assert date_order_evidence(s("13/04/2024")) == (True, True, False)
    assert date_order_evidence(s("04/13/2024")) == (True, False, True)
    assert date_order_evidence(s("2024-04-13")) == (False, False, False)


def test_booleans():
    values = s("Sim", "NÃO", "nao", " sim ", "talvez")
    family = boolean_family(values)
    assert parse_booleans(values, family).tolist() == [True, False, False, True, pd.NA]
    assert boolean_family(s("SP", "RJ")) is None
    assert parse_booleans(s("TRUE", "FALSE"), boolean_family(s("TRUE", "FALSE"))).tolist() == [
        True,
        False,
    ]
