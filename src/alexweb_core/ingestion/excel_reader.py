"""Leitura segura de pastas de trabalho do Excel (.xlsx).

A leitura usa o ``python-calamine``, leitor escrito em Rust, cerca de 20 vezes mais rápido
que o openpyxl em bases grandes (ver decisão 0005).

Medidas de segurança:
- o arquivo é inspecionado como ZIP antes de ser aberto;
- arquivos com macros (VBA) são recusados;
- o tamanho descompactado é limitado (proteção contra "zip bomb");
- o XML é interpretado sem processar definições de entidades (DTD), o que impede ataques
  como XXE e "billion laughs" (verificado em testes);
- fórmulas não são executadas: lê-se o último valor calculado salvo no arquivo.

Os valores são convertidos para texto de forma controlada, para que a etapa de
reconhecimento de tipos trate CSV e Excel da mesma maneira.
"""

import datetime as dt
import io
import zipfile

import pandas as pd
from python_calamine import CalamineWorkbook, SheetTypeEnum, SheetVisibleEnum

from alexweb_core.config import ImportLimits
from alexweb_core.ingestion.models import ImportNotice, IngestionError, SheetInfo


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


def _open_workbook(data: bytes) -> CalamineWorkbook:
    try:
        return CalamineWorkbook.from_filelike(io.BytesIO(data))
    except Exception as exc:  # o leitor pode lançar diversos tipos de erro
        raise IngestionError(
            "xlsx_ilegivel",
            "Não foi possível abrir o arquivo Excel. Ele pode estar danificado ou usar "
            "recursos não suportados.",
        ) from exc


def list_sheets(data: bytes, limits: ImportLimits) -> list[SheetInfo]:
    """Lista as abas de dados da pasta de trabalho (abas de gráfico são ignoradas)."""
    check_xlsx_safety(data, limits)
    workbook = _open_workbook(data)
    try:
        sheets = [
            SheetInfo(meta.name, meta.visible != SheetVisibleEnum.Visible)
            for meta in workbook.sheets_metadata
            if meta.typ == SheetTypeEnum.WorkSheet
        ]
    finally:
        workbook.close()
    if not sheets:
        raise IngestionError("xlsx_sem_abas", "A pasta de trabalho não contém abas de dados.")
    return sheets


def cell_to_text(value: object) -> str | None:
    """Converte o valor de uma célula do Excel em texto.

    - vazio: ``None``;
    - números: até 15 algarismos significativos, a precisão do Excel (``10``, ``1234.5``);
    - datas: formato ISO (``2024-03-15`` ou ``2024-03-15 10:30:00``);
    - lógicos: ``TRUE`` e ``FALSE``.
    """
    if value is None or value == "":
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


def read_sheet(
    data: bytes, sheet: str, limits: ImportLimits
) -> tuple[pd.DataFrame, list[ImportNotice]]:
    """Lê uma aba e devolve (todas as linhas com colunas posicionais, avisos).

    A separação entre cabeçalho e registros é feita depois (ver ``structure.py``).
    """
    check_xlsx_safety(data, limits)
    # Linhas vazias antes do cabeçalho e depois do último registro não fazem parte da
    # tabela. As vazias entre registros são guardadas só quando aparece um registro depois
    # delas, para não ocupar memória com planilhas formatadas até o fim.
    rows: list[list[str | None]] = []
    pending_empty = 0
    width = 0
    notices: list[ImportNotice] = []

    workbook = _open_workbook(data)
    try:
        if sheet not in workbook.sheet_names:
            raise IngestionError("aba_inexistente", f"A aba {sheet!r} não existe no arquivo.")
        try:
            worksheet = workbook.get_sheet_by_name(sheet)
            raw_rows = worksheet.iter_rows()
            merged = worksheet.merged_cell_ranges or []
        except Exception as exc:
            raise IngestionError(
                "aba_ilegivel", f"Não foi possível ler a aba {sheet!r}. Ela pode estar danificada."
            ) from exc

        for values in raw_rows:
            row = [cell_to_text(value) for value in values]
            filled = [i for i, value in enumerate(row) if value is not None]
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
    finally:
        workbook.close()

    if not rows:
        raise IngestionError("aba_vazia", f"A aba {sheet!r} está vazia.")
    if width > limits.max_columns:
        raise IngestionError(
            "colunas_demais",
            f"A aba tem {width} colunas; o limite é {limits.max_columns}.",
        )
    if merged:
        notices.append(
            ImportNotice(
                "celulas_mescladas",
                f"A aba tem {len(merged)} grupo(s) de células mescladas. Apenas a primeira célula "
                "de cada grupo contém o valor; as demais foram lidas como vazias.",
            )
        )

    padded = [(row + [None] * width)[:width] for row in rows]
    return pd.DataFrame(padded, columns=range(width), dtype=object), notices
