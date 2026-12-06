"""Leitura segura de pastas de trabalho do Excel (.xlsx).

Medidas de segurança:
- o arquivo é inspecionado como ZIP antes de ser aberto;
- arquivos com macros (VBA) são recusados;
- o tamanho descompactado é limitado (proteção contra "zip bomb");
- o XML é interpretado com a proteção do ``defusedxml`` (usada pelo openpyxl);
- fórmulas não são executadas: lê-se o último valor calculado salvo no arquivo.

Os valores são convertidos para texto de forma controlada, para que a etapa de
reconhecimento de tipos trate CSV e Excel da mesma maneira.
"""

import datetime as dt
import io
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager

import pandas as pd
from openpyxl import load_workbook
from openpyxl.workbook.workbook import Workbook

from alexweb_core.config import ImportLimits
from alexweb_core.ingestion.models import IngestionError, SheetInfo


def check_xlsx_safety(data: bytes, limits: ImportLimits) -> None:
    """Valida a estrutura do arquivo antes de abri-lo."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise IngestionError(
            "xlsx_corrompido", "O arquivo Excel está danificado ou incompleto."
        ) from exc
    with archive:
        names = archive.namelist()
        if "xl/workbook.xml" not in names:
            raise IngestionError(
                "xlsx_invalido", "O arquivo não é uma pasta de trabalho do Excel (.xlsx) válida."
            )
        if any(name.lower().endswith("vbaproject.bin") for name in names):
            raise IngestionError(
                "xlsx_com_macro",
                "Arquivos com macros não são aceitos por segurança. "
                "Salve uma cópia como .xlsx (sem macros) e tente novamente.",
            )
        uncompressed = sum(info.file_size for info in archive.infolist())
        if uncompressed > limits.max_uncompressed_bytes:
            raise IngestionError(
                "xlsx_descompactado_grande",
                "O conteúdo descompactado do arquivo Excel é grande demais para ser processado "
                "com segurança.",
            )


@contextmanager
def _open_workbook(data: bytes) -> Iterator[Workbook]:
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:  # o openpyxl pode lançar diversos tipos de erro
        raise IngestionError(
            "xlsx_ilegivel",
            "Não foi possível abrir o arquivo Excel. Ele pode estar danificado ou usar "
            "recursos não suportados.",
        ) from exc
    try:
        yield workbook
    finally:
        workbook.close()


def list_sheets(data: bytes, limits: ImportLimits) -> list[SheetInfo]:
    """Lista as abas de dados da pasta de trabalho (abas de gráfico são ignoradas)."""
    check_xlsx_safety(data, limits)
    with _open_workbook(data) as workbook:
        sheets = [
            SheetInfo(ws.title, ws.sheet_state != "visible")
            for ws in workbook.worksheets
            if hasattr(ws, "iter_rows")
        ]
    if not sheets:
        raise IngestionError("xlsx_sem_abas", "A pasta de trabalho não contém abas de dados.")
    return sheets


def cell_to_text(value: object) -> str | None:
    """Converte o valor de uma célula do Excel em texto.

    - números inteiros: sem casas decimais (``10``);
    - números reais: até 15 algarismos significativos, a precisão do Excel (``1234.5``);
    - datas: formato ISO (``2024-03-15`` ou ``2024-03-15 10:30:00``);
    - lógicos: ``TRUE`` e ``FALSE``.
    """
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.15g}"
    if isinstance(value, dt.datetime):
        if value.time() == dt.time(0, 0):
            return value.date().isoformat()
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, dt.date | dt.time):
        return value.isoformat()
    return str(value)


def read_sheet(data: bytes, sheet: str, limits: ImportLimits) -> tuple[list[object], pd.DataFrame]:
    """Lê uma aba e devolve (cabeçalho original, registros com colunas posicionais)."""
    check_xlsx_safety(data, limits)
    # Linhas vazias antes do cabeçalho e depois do último registro não fazem parte da
    # tabela. As vazias entre registros são guardadas só quando aparece um registro depois
    # delas, para não ocupar memória com planilhas formatadas até o fim.
    rows: list[list[str | None]] = []
    pending_empty = 0
    width = 0

    with _open_workbook(data) as workbook:
        if sheet not in workbook.sheetnames:
            raise IngestionError("aba_inexistente", f"A aba {sheet!r} não existe no arquivo.")
        worksheet = workbook[sheet]
        if not hasattr(worksheet, "iter_rows"):
            raise IngestionError("aba_sem_dados", f"A aba {sheet!r} não contém uma tabela.")
        # Ignora a dimensão declarada no arquivo, que alguns programas gravam errada.
        worksheet.reset_dimensions()
        for values in worksheet.iter_rows(values_only=True):
            row = [cell_to_text(value) for value in values]
            filled = [i for i, value in enumerate(row) if value not in (None, "")]
            if not filled:
                if rows:
                    pending_empty += 1
                continue
            rows.extend([] for _ in range(pending_empty))
            pending_empty = 0
            rows.append(row)
            width = max(width, filled[-1] + 1)
            if len(rows) - 1 > limits.max_rows:
                raise IngestionError(
                    "linhas_demais",
                    f"A aba tem mais de {limits.max_rows:,} registros, o limite atual.".replace(
                        ",", "."
                    ),
                )

    if not rows:
        raise IngestionError("aba_vazia", f"A aba {sheet!r} está vazia.")
    if width > limits.max_columns:
        raise IngestionError(
            "colunas_demais",
            f"A aba tem {width} colunas; o limite é {limits.max_columns}.",
        )

    padded = [(row + [None] * width)[:width] for row in rows]
    header = padded[0]
    body = pd.DataFrame(padded[1:], columns=range(width), dtype=object)
    return header, body
