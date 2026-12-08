"""Leitura de arquivos CSV como texto bruto."""

import csv
import io

import pandas as pd

from alexweb_core.config import ImportLimits
from alexweb_core.ingestion.models import IngestionError

HEADER_ALLOWANCE = 2
"""Linhas lidas além do limite de registros, para detectar quando ele é ultrapassado."""


def _scan_field_counts(text: str, delimiter: str) -> list[int]:
    """Quantidade de campos de cada linha não vazia do arquivo, sem guardar os dados."""
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    counts: list[int] = []
    try:
        for row in reader:
            if row:  # linha em branco: ignorada, como na leitura do pandas
                counts.append(len(row))
    except csv.Error as exc:
        raise IngestionError(
            "csv_malformado",
            f"O arquivo CSV está malformado perto da linha {reader.line_num}: {exc}.",
        ) from exc
    return counts


def read_csv_text(
    text: str, delimiter: str, limits: ImportLimits
) -> tuple[pd.DataFrame, list[int]]:
    """Lê um texto CSV mantendo todos os valores como texto.

    Linhas com menos campos são completadas com vazios e as que têm mais geram colunas
    adicionais. Nenhuma linha é descartada silenciosamente. A separação entre cabeçalho
    e registros é feita depois (ver ``structure.py``).

    Returns:
        (todas as linhas com colunas posicionais, quantidade de campos de cada linha).
    """
    if not text.strip():
        raise IngestionError("arquivo_vazio", "O arquivo está vazio.")

    counts = _scan_field_counts(text, delimiter)
    max_fields = max(counts, default=0)
    if max_fields > limits.max_columns:
        raise IngestionError(
            "colunas_demais",
            f"O arquivo tem {max_fields} colunas; o limite é {limits.max_columns}.",
        )

    frame = pd.read_csv(
        io.StringIO(text),
        sep=delimiter,
        header=None,
        names=range(max_fields),
        dtype=str,
        keep_default_na=False,
        na_filter=False,
        skip_blank_lines=True,
        nrows=limits.max_rows + HEADER_ALLOWANCE,
    )
    if len(frame) - 1 > limits.max_rows:
        raise IngestionError(
            "linhas_demais",
            f"O arquivo tem mais de {limits.max_rows:,} registros, o limite atual.".replace(
                ",", "."
            ),
        )
    return frame, counts
