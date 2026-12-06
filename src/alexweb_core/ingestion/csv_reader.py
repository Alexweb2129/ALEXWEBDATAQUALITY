"""Leitura de arquivos CSV como texto bruto."""

import csv
import io

import pandas as pd

from alexweb_core.config import ImportLimits
from alexweb_core.ingestion.models import ImportNotice, IngestionError


def _scan_structure(text: str, delimiter: str) -> tuple[int, int, list[int]]:
    """Percorre o arquivo contando campos por registro, sem guardar os dados.

    Returns:
        (campos do cabeçalho, maior quantidade de campos, números dos registros cuja
        quantidade de campos difere do cabeçalho).
    """
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    header_fields = 0
    max_fields = 0
    irregular: list[int] = []
    record = 0
    try:
        for row in reader:
            if not row:  # linha em branco: ignorada, como na leitura do pandas
                continue
            if record == 0:
                header_fields = len(row)
            elif len(row) != header_fields:
                irregular.append(record)
            max_fields = max(max_fields, len(row))
            record += 1
    except csv.Error as exc:
        raise IngestionError(
            "csv_malformado",
            f"O arquivo CSV está malformado perto da linha {reader.line_num}: {exc}.",
        ) from exc
    return header_fields, max_fields, irregular


def read_csv_text(
    text: str, delimiter: str, limits: ImportLimits
) -> tuple[list[object], pd.DataFrame, list[ImportNotice]]:
    """Lê um texto CSV mantendo todos os valores como texto.

    Registros com quantidade de campos diferente do cabeçalho são preservados: os
    que têm menos campos são completados com vazios e os que têm mais geram colunas
    adicionais. Nenhuma linha é descartada silenciosamente.

    Returns:
        (cabeçalho original, registros de dados com colunas posicionais, avisos).
    """
    if not text.strip():
        raise IngestionError("arquivo_vazio", "O arquivo está vazio.")

    header_fields, max_fields, irregular = _scan_structure(text, delimiter)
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
        nrows=limits.max_rows + 2,
    )
    if len(frame) - 1 > limits.max_rows:
        raise IngestionError(
            "linhas_demais",
            f"O arquivo tem mais de {limits.max_rows:,} registros, o limite atual.".replace(
                ",", "."
            ),
        )

    notices: list[ImportNotice] = []
    if irregular:
        sample = ", ".join(str(n) for n in irregular[:5])
        more = f" e mais {len(irregular) - 5}" if len(irregular) > 5 else ""
        notices.append(
            ImportNotice(
                "registros_irregulares",
                f"{len(irregular)} registro(s) têm quantidade de campos diferente do cabeçalho "
                f"({header_fields}). Eles foram mantidos; campos faltantes ficaram vazios. "
                f"Registros: {sample}{more}.",
            )
        )

    header = frame.iloc[0].tolist()
    body = frame.iloc[1:].reset_index(drop=True)
    return header, body, notices
