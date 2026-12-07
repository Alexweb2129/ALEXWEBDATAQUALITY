"""Conversão da base de texto para os tipos do esquema."""

import pandas as pd

from alexweb_core.schema import (
    DataKind,
    DateOrder,
    NumberFormat,
    convert,
    convert_column,
    evaluate_column,
    infer_schema,
)


def s(*values) -> pd.Series:
    return pd.Series(values, dtype="string")


def test_convert_numbers_and_mask():
    typed, bad = convert_column(s("1.234,56", pd.NA, "abc", "R$ 2,00"), DataKind.DECIMAL)
    assert str(typed.dtype) == "Float64"
    assert typed.iloc[0] == 1234.56
    assert typed.iloc[3] == 2.0
    assert pd.isna(typed.iloc[1]) and pd.isna(typed.iloc[2])
    # Ausente na origem não é "não conforme"; texto incompatível é.
    assert bad.tolist() == [False, False, True, False]


def test_convert_integers_preserve_precision_and_reject_decimals():
    typed, bad = convert_column(s("9007199254740993", "1,5", "-3"), DataKind.INTEGER)
    assert str(typed.dtype) == "Int64"
    assert typed.iloc[0] == 9007199254740993  # 2**53 + 1, perderia precisão como float
    assert typed.iloc[2] == -3
    assert bad.tolist() == [False, True, False]


def test_convert_integer_overflow_is_nonconforming():
    typed, bad = convert_column(s("99999999999999999999", "1"), DataKind.INTEGER, NumberFormat.INTL)
    assert bad.tolist() == [True, False]
    assert typed.iloc[1] == 1


def test_convert_dates_follow_order():
    dmy, _ = convert_column(s("03/04/2024"), DataKind.DATE, date_order=DateOrder.DMY)
    mdy, _ = convert_column(s("03/04/2024"), DataKind.DATE, date_order=DateOrder.MDY)
    assert dmy.iloc[0] == pd.Timestamp(2024, 4, 3)
    assert mdy.iloc[0] == pd.Timestamp(2024, 3, 4)
    _, bad = convert_column(s("31/02/2024", "01/02/2024"), DataKind.DATE)
    assert bad.tolist() == [True, False]


def test_convert_date_drops_time_and_datetime_keeps_it():
    values = s("2024-03-04 10:30")
    date, _ = convert_column(values, DataKind.DATE)
    stamp, _ = convert_column(values, DataKind.DATETIME)
    assert date.iloc[0] == pd.Timestamp(2024, 3, 4)
    assert stamp.iloc[0] == pd.Timestamp(2024, 3, 4, 10, 30)


def test_convert_booleans():
    typed, bad = convert_column(s("Sim", "não", "talvez", pd.NA), DataKind.BOOLEAN)
    assert str(typed.dtype) == "boolean"
    assert typed.tolist()[:2] == [True, False]
    assert bad.tolist() == [False, False, True, False]


def test_convert_text_is_unchanged():
    values = s("007", pd.NA)
    typed, bad = convert_column(values, DataKind.TEXT)
    assert typed.iloc[0] == "007"
    assert not bad.any()


def test_convert_dataset_uses_schema_and_overrides():
    data = pd.DataFrame(
        {"cpf": s("01234567890", "12345678909"), "valor": s("1,5", "x"), "n": s("1", "2")}
    )
    schema = infer_schema(data)
    schema.columns["valor"] = evaluate_column(data["valor"], "valor", DataKind.DECIMAL)
    result = convert(data, schema)
    assert result.data["cpf"].tolist() == ["01234567890", "12345678909"]
    assert result.data["valor"].iloc[0] == 1.5
    assert result.nonconforming_by_column.to_dict() == {"cpf": 0, "valor": 1, "n": 0}
    assert data["valor"].tolist() == ["1,5", "x"]  # a base original não é alterada
