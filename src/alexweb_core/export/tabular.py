"""Exportação da base em CSV (formato brasileiro ou internacional) e XLSX.

Convenções (ver `docs/metodologia/exportacao.md`):

- Números e datas conformes com o tipo são reescritos no formato escolhido; valores não
  conformes e colunas de texto saem como estão. Assim, reimportar o arquivo reproduz os
  valores tipados.
- CSV brasileiro: ``;``, vírgula decimal, datas dd/mm/aaaa, UTF-8 com BOM (o Excel
  reconhece os acentos). CSV internacional: ``,``, ponto decimal, datas aaaa-mm-dd,
  UTF-8. Números sem separador de milhar. Ausentes como campo vazio.
- XLSX: números e datas como tipos nativos do Excel e textos sempre como texto.
- **Injeção de fórmulas** (CSV): textos que começam com ``=``, ``+``, ``-``, ``@``,
  tabulação ou retorno de carro recebem um apóstrofo no início, para que planilhas não os
  executem. Números (como ``-30`` ou ``-1.234,56``) não são alterados. No XLSX os textos
  são gravados com o tipo texto e nunca viram fórmula, sem alteração do conteúdo.
"""

import csv
import datetime as dt
import io
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

import pandas as pd

from alexweb_core.schema import DataKind, DatasetSchema, NumberFormat, TypedDataset
from alexweb_core.schema.parsers import parse_number

FORMULA_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")
MAX_EXACT_INTEGER = 2**53
"""Maior inteiro que o Excel guarda sem perda (precisão dupla); acima disso, texto."""


class ExportFormat(StrEnum):
    CSV_BR = "csv-br"
    CSV_INTL = "csv-intl"
    XLSX = "xlsx"

    @property
    def label(self) -> str:
        return {
            ExportFormat.CSV_BR: "CSV brasileiro (; e vírgula decimal)",
            ExportFormat.CSV_INTL: "CSV internacional (, e ponto decimal)",
            ExportFormat.XLSX: "Excel (XLSX)",
        }[self]

    @property
    def extension(self) -> str:
        return "xlsx" if self is ExportFormat.XLSX else "csv"

    @property
    def mime(self) -> str:
        if self is ExportFormat.XLSX:
            return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return "text/csv"


@dataclass(frozen=True)
class ExportResult:
    """Arquivo gerado e o que foi feito para gerá-lo.

    Attributes:
        neutralized: textos que receberam o apóstrofo contra injeção de fórmulas (CSV).
        formula_like: textos que começam como fórmula (no XLSX, gravados como texto).
        kept_as_text: valores não conformes com o tipo, exportados como estavam.
    """

    content: bytes
    file_name: str
    mime: str
    n_rows: int
    n_columns: int
    neutralized: int
    formula_like: int
    kept_as_text: int


def is_number_text(text: str) -> bool:
    """Verdadeiro quando o texto é um número no formato brasileiro ou internacional."""
    stripped = text.strip()
    return any(parse_number(stripped, fmt) is not None for fmt in NumberFormat)


def looks_like_formula(text: str) -> bool:
    """Texto que uma planilha poderia interpretar como fórmula (números não contam)."""
    return bool(text) and text.startswith(FORMULA_TRIGGERS) and not is_number_text(text)


def neutralize(text: str) -> str:
    """Acrescenta um apóstrofo aos textos que começam como fórmula."""
    return "'" + text if looks_like_formula(text) else text


def format_decimal(value: float, number_format: NumberFormat) -> str:
    """Representação mais curta que reproduz o número, sem notação científica."""
    text = format(Decimal(repr(float(value))), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",") if number_format is NumberFormat.BR else text


def _date_patterns(fmt: ExportFormat) -> tuple[str, str]:
    if fmt is ExportFormat.CSV_BR:
        return "%d/%m/%Y", "%d/%m/%Y %H:%M:%S"
    return "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"


def _column_values(raw: pd.Series, typed: pd.Series, bad: pd.Series, kind: DataKind, fmt):
    """Valores de uma coluna prontos para gravar (texto no CSV; nativos no XLSX)."""
    values: list = []
    number_format = NumberFormat.BR if fmt is ExportFormat.CSV_BR else NumberFormat.INTL
    date_pattern, datetime_pattern = _date_patterns(fmt)
    for text, value, nonconforming in zip(raw.tolist(), typed.tolist(), bad.tolist(), strict=True):
        if text is None or text is pd.NA:
            values.append(None)
        elif nonconforming or kind in (DataKind.TEXT, DataKind.BOOLEAN):
            values.append(str(text))
        elif kind is DataKind.INTEGER:
            number = int(value)
            if fmt is ExportFormat.XLSX:
                values.append(number if abs(number) <= MAX_EXACT_INTEGER else str(number))
            else:
                values.append(str(number))
        elif kind is DataKind.DECIMAL:
            values.append(
                float(value) if fmt is ExportFormat.XLSX else format_decimal(value, number_format)
            )
        else:  # data ou data e hora
            stamp = pd.Timestamp(value)
            if fmt is ExportFormat.XLSX:
                values.append(stamp.date() if kind is DataKind.DATE else stamp.to_pydatetime())
            else:
                pattern = date_pattern if kind is DataKind.DATE else datetime_pattern
                values.append(stamp.strftime(pattern))
    return values


def export_dataset(
    data: pd.DataFrame,
    typed: TypedDataset,
    schema: DatasetSchema,
    fmt: ExportFormat,
    protect: bool = True,
    stem: str = "base",
) -> ExportResult:
    """Gera o arquivo de exportação da base (de texto), com os tipos do esquema."""
    columns = {}
    kept = 0
    for name in data.columns:
        bad = typed.nonconforming[name]
        kind = schema[name].kind
        if kind not in (DataKind.TEXT, DataKind.BOOLEAN):
            kept += int(bad.sum())
        columns[name] = _column_values(data[name], typed.data[name], bad, kind, fmt)

    texts = [
        v
        for name in data.columns
        for v, raw_text in zip(columns[name], data[name].tolist(), strict=True)
        if isinstance(v, str) and v == raw_text
    ]
    formula_like = sum(looks_like_formula(v) for v in texts)
    file_name = f"{stem}.{fmt.extension}"

    if fmt is ExportFormat.XLSX:
        content = _xlsx(list(data.columns), columns, len(data))
        neutralized = 0
    else:
        neutralized = formula_like if protect else 0
        content = _csv(list(data.columns), columns, len(data), fmt, protect)
    return ExportResult(
        content=content,
        file_name=file_name,
        mime=fmt.mime,
        n_rows=len(data),
        n_columns=data.shape[1],
        neutralized=neutralized,
        formula_like=formula_like,
        kept_as_text=kept,
    )


def _csv(header: list[str], columns: dict, n_rows: int, fmt: ExportFormat, protect: bool) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(
        buffer, delimiter=";" if fmt is ExportFormat.CSV_BR else ",", lineterminator="\r\n"
    )
    clean = neutralize if protect else (lambda text: text)
    writer.writerow([clean(h) for h in header])
    lists = [columns[h] for h in header]
    for i in range(n_rows):
        writer.writerow(["" if col[i] is None else clean(col[i]) for col in lists])
    encoding = "utf-8-sig" if fmt is ExportFormat.CSV_BR else "utf-8"
    return buffer.getvalue().encode(encoding)


def _xlsx(header: list[str], columns: dict, n_rows: int) -> bytes:
    from openpyxl import Workbook  # importado só aqui: a exportação XLSX é opcional na sessão
    from openpyxl.cell import WriteOnlyCell

    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("dados")

    def cell(value):
        if isinstance(value, str):
            if not value.startswith("="):
                return value  # o openpyxl só trata como fórmula o texto iniciado por "="
            text = WriteOnlyCell(sheet, value)
            text.data_type = "s"  # nunca fórmula
            return text
        if isinstance(value, dt.datetime):
            stamp = WriteOnlyCell(sheet, value)
            stamp.number_format = "dd/mm/yyyy hh:mm:ss"
            return stamp
        if isinstance(value, dt.date):
            day = WriteOnlyCell(sheet, value)
            day.number_format = "dd/mm/yyyy"
            return day
        return value

    sheet.append([cell(str(h)) for h in header])
    lists = [columns[h] for h in header]
    for i in range(n_rows):
        sheet.append([cell(col[i]) for col in lists])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
