"""Estrutura da tabela: linha do cabeçalho, linhas e colunas totalmente vazias.

Planilhas montadas para leitura humana costumam ter um título acima da tabela
("JANEIRO", "Relatório de vendas"), linhas em branco entre os registros e colunas
vazias usadas como espaçamento. Esta etapa recebe a grade bruta lida do arquivo
(todas as linhas, incluindo o cabeçalho) e:

1. localiza a linha do cabeçalho (detecção automática ou escolha do usuário);
2. separa o cabeçalho dos registros;
3. identifica linhas e colunas sem nenhum valor preenchido.

Uma célula é considerada **em branco** quando está vazia ou contém apenas espaços.
Textos como ``NA`` ou ``-`` não são brancos: são marcadores de ausência, tratados em
seguida, e uma linha formada por eles ainda é um registro.
"""

import math
import re

import pandas as pd

from alexweb_core.ingestion.models import ImportNotice, IngestionError

EMPTY_ROW = "(linha vazia)"

HEADER_SEARCH_ROWS = 20
"""Linhas examinadas na procura do cabeçalho (e oferecidas para escolha manual)."""

WIDTH_SAMPLE_ROWS = 50
"""Linhas usadas para medir a largura típica da tabela."""

_NUMBER_OR_DATE = re.compile(
    r"^[+-]?\s*(R\$\s*)?[\d.,]+\s*%?$"  # 10, 1.234,56, R$ 9,90, 12%
    r"|^\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}"  # 15/03/2024, 2024-03-15
)


def blank_mask(grid: pd.DataFrame) -> pd.DataFrame:
    """Máscara das células em branco (vazias ou só com espaços)."""
    if grid.empty:
        return pd.DataFrame(True, index=grid.index, columns=grid.columns, dtype=bool)
    return grid.astype("string").apply(lambda column: column.str.strip().eq("").fillna(True))


def _row_preview(values: list[object], limit: int = 6) -> str:
    filled = [str(v).strip() for v in values if v is not None and str(v).strip()]
    if not filled:
        return EMPTY_ROW
    shown = " | ".join(filled[:limit])
    return shown + (" | …" if len(filled) > limit else "")


def top_rows(grid: pd.DataFrame, n: int = HEADER_SEARCH_ROWS) -> list[str]:
    """Resumo das primeiras linhas da grade, para a escolha manual do cabeçalho."""
    return [_row_preview(row) for row in grid.head(n).itertuples(index=False)]


def detect_header_row(grid: pd.DataFrame) -> int:
    """Posição (a partir de 0) da linha que provavelmente contém o cabeçalho.

    Regra: a primeira linha, entre as 20 primeiras, que

    - tenha pelo menos metade das células preenchidas da linha mais larga das
      50 primeiras (e no mínimo duas), descartando títulos de uma ou duas células;
    - seja formada majoritariamente por textos que não são números nem datas.

    Se nenhuma linha atender aos critérios, ou se a tabela tiver uma única coluna, a
    primeira linha é usada, como na leitura tradicional.
    """
    filled = ~blank_mask(grid.head(WIDTH_SAMPLE_ROWS))
    widths = filled.sum(axis=1)
    widest = int(widths.max()) if len(widths) else 0
    if widest <= 1:
        return 0
    minimum = max(2, math.ceil(widest / 2))
    for position in range(min(HEADER_SEARCH_ROWS, len(grid))):
        if widths.iloc[position] < minimum:
            continue
        row = grid.iloc[position][filled.iloc[position].to_numpy()]
        values = [str(v).strip() for v in row]
        numeric = sum(bool(_NUMBER_OR_DATE.match(v)) for v in values)
        if numeric * 2 < len(values):
            return position
    return 0


def split_header(
    grid: pd.DataFrame,
    header_row: int | None,
    field_counts: list[int] | None = None,
) -> tuple[int, list[object], pd.DataFrame, list[ImportNotice]]:
    """Separa o cabeçalho dos registros.

    Args:
        grid: todas as linhas lidas, com colunas posicionais.
        header_row: posição do cabeçalho escolhida pelo usuário, ou ``None`` para
            detectar automaticamente.
        field_counts: quantidade de campos de cada linha no arquivo original (CSV),
            usada para sinalizar registros irregulares em relação ao cabeçalho.

    Returns:
        (posição do cabeçalho, cabeçalho, registros, avisos).
    """
    if grid.empty:
        raise IngestionError("arquivo_vazio", "O arquivo não contém dados.")
    notices: list[ImportNotice] = []
    automatic = header_row is None
    position = detect_header_row(grid) if automatic else header_row
    if not 0 <= position < len(grid):
        raise IngestionError(
            "cabecalho_invalido",
            f"A linha {position + 1} não existe no arquivo; escolha outra linha de cabeçalho.",
        )
    if position > 0:
        skipped = [text for text in top_rows(grid, position) if text != EMPTY_ROW]
        how = "identificado automaticamente" if automatic else "escolhido por você"
        notices.append(
            ImportNotice(
                "linhas_acima_do_cabecalho",
                f"O cabeçalho foi {how} na linha {position + 1}. "
                f"{position} linha(s) acima dele foram desconsideradas: "
                + ("; ".join(f"“{text}”" for text in skipped[:3]) or "linhas vazias")
                + (" …" if len(skipped) > 3 else "")
                + ". Ajuste em “Estrutura da tabela”, se necessário.",
            )
        )

    header = grid.iloc[position].tolist()
    body = grid.iloc[position + 1 :].reset_index(drop=True)

    if field_counts is not None and len(field_counts) == len(grid):
        expected = field_counts[position]
        irregular = [
            record
            for record, count in enumerate(field_counts[position + 1 :], start=1)
            if count != expected
        ]
        if irregular:
            sample = ", ".join(str(n) for n in irregular[:5])
            more = f" e mais {len(irregular) - 5}" if len(irregular) > 5 else ""
            notices.append(
                ImportNotice(
                    "registros_irregulares",
                    f"{len(irregular)} registro(s) têm quantidade de campos diferente do "
                    f"cabeçalho ({expected}). Eles foram mantidos; campos faltantes ficaram "
                    f"vazios. Registros: {sample}{more}.",
                )
            )
    return position, header, body, notices


def empty_rows_and_columns(body: pd.DataFrame) -> tuple[pd.Series, list[object]]:
    """Linhas e colunas sem nenhum valor preenchido nos registros.

    Returns:
        (máscara das linhas vazias, rótulos das colunas vazias).
    """
    blank = blank_mask(body)
    rows = blank.all(axis=1) if body.shape[1] else pd.Series(False, index=body.index)
    columns = [label for label in body.columns if len(body) and blank[label].all()]
    return rows, columns
