"""Conversão da base de texto para os tipos definidos no esquema.

A base importada permanece intacta. A conversão gera uma nova base tipada e uma máscara
que aponta os valores **não conformes**: preenchidos na origem, mas incompatíveis com o
tipo da coluna. Esses valores ficam ausentes na base tipada, para que os cálculos
estatísticos os ignorem, e são contados pela avaliação de qualidade.
"""

from dataclasses import dataclass

import pandas as pd

from alexweb_core.schema.models import DataKind, DatasetSchema, DateOrder, NumberFormat
from alexweb_core.schema.parsers import (
    boolean_family,
    parse_booleans,
    parse_dates,
    parse_numbers,
)

_DTYPES = {
    DataKind.TEXT: "string",
    DataKind.INTEGER: "Int64",
    DataKind.DECIMAL: "Float64",
    DataKind.DATE: "datetime64[ns]",
    DataKind.DATETIME: "datetime64[ns]",
    DataKind.BOOLEAN: "boolean",
}


@dataclass(frozen=True)
class TypedDataset:
    """Base convertida e máscara de valores não conformes (mesmo formato da base)."""

    data: pd.DataFrame
    nonconforming: pd.DataFrame

    @property
    def nonconforming_by_column(self) -> pd.Series:
        return self.nonconforming.sum().astype(int)


_INT64_MIN, _INT64_MAX = -(2**63), 2**63 - 1


def _as_int64(value: object) -> int | None:
    """Inteiro representável em 64 bits; ``None`` para decimais e valores fora do limite."""
    if value is None or not float(value).is_integer():
        return None
    number = int(value)
    return number if _INT64_MIN <= number <= _INT64_MAX else None


def _parse_distinct(
    values: pd.Series,
    kind: DataKind,
    number_format: NumberFormat | None,
    date_order: DateOrder | None,
) -> pd.Series:
    if kind in (DataKind.INTEGER, DataKind.DECIMAL):
        parsed = parse_numbers(values, number_format or NumberFormat.BR)
        if kind is DataKind.INTEGER:
            parsed = pd.Series([_as_int64(v) for v in parsed], index=parsed.index, dtype=object)
        return parsed
    if kind in (DataKind.DATE, DataKind.DATETIME):
        return parse_dates(values, date_order or DateOrder.DMY)
    if kind is DataKind.BOOLEAN:
        family = boolean_family(values)
        if family is None:
            return pd.Series(pd.NA, index=values.index, dtype="boolean")
        return parse_booleans(values, family)
    return values


def convert_column(
    series: pd.Series,
    kind: DataKind,
    number_format: NumberFormat | None = None,
    date_order: DateOrder | None = None,
) -> tuple[pd.Series, pd.Series]:
    """Converte uma coluna de texto e devolve (valores tipados, máscara de não conformes)."""
    text = series.astype("string")
    if kind is DataKind.TEXT:
        return text, pd.Series(False, index=series.index)
    distinct = pd.Series(text.dropna().unique(), dtype="string")
    parsed = _parse_distinct(distinct, kind, number_format, date_order)
    mapping = dict(zip(distinct.tolist(), parsed.tolist(), strict=True))
    # Lista do Python em vez de Series.map: evita que inteiros grandes passem por float.
    values = [None if v is pd.NA else mapping[v] for v in text.tolist()]
    values = [None if v is None or v is pd.NA or v is pd.NaT else v for v in values]
    if kind in (DataKind.DATE, DataKind.DATETIME):
        typed = pd.Series(pd.to_datetime(values), index=series.index).astype(_DTYPES[kind])
        if kind is DataKind.DATE:
            typed = typed.dt.normalize()
    else:
        typed = pd.Series(pd.array(values, dtype=_DTYPES[kind]), index=series.index)
    nonconforming = text.notna() & typed.isna()
    return typed, nonconforming.astype(bool)


def convert(data: pd.DataFrame, schema: DatasetSchema) -> TypedDataset:
    """Converte todas as colunas da base de acordo com o esquema."""
    typed, masks = {}, {}
    for name in data.columns:
        column = schema[name]
        typed[name], masks[name] = convert_column(
            data[name], column.kind, column.number_format, column.date_order
        )
    return TypedDataset(
        pd.DataFrame(typed, index=data.index), pd.DataFrame(masks, index=data.index)
    )
