"""Linha do cabeçalho e linhas/colunas vazias (regra documentada em structure.py)."""

import pandas as pd
import pytest

from alexweb_core.ingestion import IngestionError
from alexweb_core.ingestion.structure import (
    blank_mask,
    detect_header_row,
    empty_rows_and_columns,
    split_header,
)


def grid(*rows) -> pd.DataFrame:
    width = max(len(r) for r in rows)
    return pd.DataFrame([list(r) + [None] * (width - len(r)) for r in rows], dtype=object)


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        # Cabeçalho na primeira linha: comportamento tradicional.
        ((["id", "nome"], ["1", "Ana"]), 0),
        # Título de uma célula acima da tabela.
        ((["JANEIRO"], ["data", "cliente", "valor"], ["05/01/2024", "Ana", "10"]), 1),
        # Título, subtítulo e linha vazia.
        (
            (
                ["Relatório de vendas"],
                ["Emitido em 05/02/2024"],
                [None, None, None],
                ["data", "cliente", "valor"],
                ["05/01/2024", "Ana", "10"],
            ),
            3,
        ),
        # Título com duas células ("Relatório", "2024") numa tabela de 4 colunas.
        ((["Relatório", "2024"], ["a", "b", "c", "d"], ["1", "2", "3", "4"]), 1),
        # Cabeçalho com algumas células vazias continua sendo cabeçalho.
        ((["nome", None, "idade", "cidade"], ["Ana", "x", "30", "SP"]), 0),
        # Uma única coluna: não há como distinguir título de cabeçalho.
        ((["cidade"], ["São Paulo"], ["Recife"]), 0),
        # Nenhuma linha textual (só números): mantém a primeira.
        ((["2022", "2023"], ["10", "20"], ["30", "40"]), 0),
        # Números em formato brasileiro, moeda e datas não contam como texto de cabeçalho.
        ((["Totais"], ["1.234,56", "R$ 9,90", "15/03/2024"], ["x", "y", "z"]), 2),
    ],
)
def test_detect_header_row(rows, expected):
    assert detect_header_row(grid(*rows)) == expected


def test_header_search_is_limited_to_first_20_rows():
    rows = [["título"]] * 25 + [["a", "b"], ["1", "2"]]
    assert detect_header_row(grid(*rows)) == 0


def test_blank_mask_treats_spaces_as_blank_but_not_missing_tokens():
    mask = blank_mask(grid(["", "  ", None, "NA", "-"]))
    assert mask.iloc[0].tolist() == [True, True, True, False, False]


def test_empty_rows_and_columns():
    body = grid(["1", None, "a"], [None, " ", None], ["2", None, "NA"])
    rows, columns = empty_rows_and_columns(body)
    assert rows.tolist() == [False, True, False]
    assert columns == [1]


def test_empty_body_has_no_empty_rows_or_columns():
    rows, columns = empty_rows_and_columns(pd.DataFrame(columns=[0, 1], dtype=object))
    assert rows.tolist() == []
    assert columns == []


def test_split_header_reports_irregular_records_relative_to_chosen_header():
    data = grid(["Título"], ["a", "b", "c"], ["1", "2", "3"], ["4", "5"])
    position, header, body, notices = split_header(data, None, field_counts=[1, 3, 3, 2])
    assert position == 1
    assert header == ["a", "b", "c"]
    assert len(body) == 2
    irregular = next(n for n in notices if n.code == "registros_irregulares")
    assert "Registros: 2." in irregular.message  # só o registro com 2 campos


def test_split_header_rejects_row_outside_the_file():
    with pytest.raises(IngestionError) as error:
        split_header(grid(["a"], ["1"]), 5)
    assert error.value.code == "cabecalho_invalido"
