"""Importação de arquivos CSV e Excel.

Uso típico::

    from alexweb_core.ingestion import load_file

    result = load_file("vendas.csv", conteudo_em_bytes)
    result.data          # DataFrame com todas as colunas como texto
    result.notices       # avisos sobre a leitura

A importação nunca interpreta tipos de dados: tudo é lido como texto, para que zeros
à esquerda, formatos brasileiros de número e datas ambíguas sejam tratados de forma
explícita na etapa de esquema.
"""

from alexweb_core.ingestion.loader import (
    ACCEPTED_EXTENSIONS,
    detect_format,
    inspect_csv,
    list_excel_sheets,
    load_file,
)
from alexweb_core.ingestion.models import (
    DelimiterGuess,
    EncodingGuess,
    FileFormat,
    ImportNotice,
    ImportOptions,
    ImportResult,
    IngestionError,
    SheetInfo,
)
from alexweb_core.ingestion.text import DELIMITER_LABELS, ENCODING_LABELS

__all__ = [
    "ACCEPTED_EXTENSIONS",
    "DELIMITER_LABELS",
    "ENCODING_LABELS",
    "DelimiterGuess",
    "EncodingGuess",
    "FileFormat",
    "ImportNotice",
    "ImportOptions",
    "ImportResult",
    "IngestionError",
    "SheetInfo",
    "detect_format",
    "inspect_csv",
    "list_excel_sheets",
    "load_file",
]
