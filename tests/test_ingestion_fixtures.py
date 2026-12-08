"""Testes de importação com arquivos reais (tests/fixtures/importacao).

Cada caso descreve o desfecho esperado. Os arquivos são gerados por
scripts/gerar_fixtures_importacao.py e documentados no README da pasta.
"""

from pathlib import Path

import pandas as pd
import pytest

from alexweb_core.ingestion import (
    FileFormat,
    ImportOptions,
    IngestionError,
    list_excel_sheets,
    load_file,
)

FIXTURES = Path(__file__).parent / "fixtures" / "importacao"


def load(name: str, **options) -> object:
    return load_file(name, (FIXTURES / name).read_bytes(), ImportOptions(**options))


def records(result) -> list[dict]:
    """Registros com ``None`` no lugar de ``pd.NA``, para comparação simples."""
    return [
        {k: (None if pd.isna(v) else v) for k, v in row.items()}
        for row in result.data.to_dict("records")
    ]


def notice_codes(result) -> set[str]:
    return {notice.code for notice in result.notices}


# --- Arquivos que devem ser importados -------------------------------------------------


def test_utf8_com_virgula():
    result = load("utf8_virgula.csv")
    assert result.file_format is FileFormat.CSV
    assert result.encoding.encoding == "utf-8"
    assert result.delimiter.delimiter == ","
    assert records(result) == [
        {"id": "1", "cidade": "São Paulo", "valor": "10.5"},
        {"id": "2", "cidade": "Recife", "valor": "20"},
        {"id": "3", "cidade": "Curitiba", "valor": "7.25"},
    ]


def test_windows_1252_com_ponto_e_virgula_e_decimal_brasileiro():
    result = load("latin1_ponto_virgula.csv")
    assert result.encoding.encoding == "cp1252"
    assert result.delimiter.delimiter == ";"
    assert list(result.data.columns) == ["código", "descrição", "preço"]
    # Nada é convertido na importação: o valor brasileiro chega intacto como texto.
    assert result.data["preço"].tolist() == ["1.234,56", "99,90"]
    assert result.data["descrição"].tolist() == ["Ação promocional", "Caminhão"]


def test_bom_utf8_nao_contamina_o_primeiro_nome_de_coluna():
    result = load("utf8_bom_ponto_virgula.csv")
    assert result.encoding.encoding == "utf-8-sig"
    assert list(result.data.columns) == ["nome", "idade"]


@pytest.mark.parametrize(
    ("name", "delimiter", "shape"),
    [("tabulacao.tsv", "\t", (2, 2)), ("barra_vertical.txt", "|", (2, 3))],
)
def test_outros_separadores(name, delimiter, shape):
    result = load(name)
    assert result.delimiter.delimiter == delimiter
    assert result.data.shape == shape


def test_aspas_protegem_separador_quebra_de_linha_e_aspas_internas():
    result = load("aspas_com_separador.csv")
    assert result.data["observacao"].tolist() == [
        "Contém ; ponto e vírgula",
        "Texto com\nquebra de linha",
        'Aspas "duplas" internas',
    ]


def test_cabecalho_problematico_gera_nomes_unicos_e_avisos():
    result = load("cabecalho_problematico.csv")
    assert list(result.data.columns) == ["nome", "idade", "coluna_3", "nome_2", "coluna_5"]
    assert {"colunas_sem_nome", "colunas_duplicadas", "espacos_no_cabecalho"} <= notice_codes(
        result
    )


def test_so_cabecalho_importa_base_sem_registros():
    result = load("so_cabecalho.csv")
    assert result.data.shape == (0, 3)
    assert "sem_registros" in notice_codes(result)


def test_registros_irregulares_sao_preservados_e_sinalizados():
    result = load("registros_irregulares.csv")
    assert list(result.data.columns) == ["a", "b", "c", "coluna_4"]
    assert records(result) == [
        {"a": "1", "b": "2", "c": "3", "coluna_4": None},
        {"a": "4", "b": "5", "c": None, "coluna_4": None},
        {"a": "6", "b": "7", "c": "8", "coluna_4": "9"},
        {"a": "10", "b": "11", "c": "12", "coluna_4": None},
    ]
    irregular = next(n for n in result.notices if n.code == "registros_irregulares")
    assert "Registros: 2, 3." in irregular.message


def test_tokens_de_ausencia():
    result = load("tokens_ausentes.csv")
    assert result.data["texto"].isna().tolist() == [True] * 8 + [False, False]
    # "-5" é um número negativo, não um marcador de ausência.
    assert result.data["texto"].tolist()[8:] == ["valor", "-5"]
    assert result.missing_by_token == {
        "(vazio)": 2,
        "NA": 1,
        "N/A": 1,
        "null": 1,
        "None": 1,
        "nan": 1,
        "-": 1,
    }
    assert result.missing_cells == 8


def test_tokens_personalizados_e_espacos_preservados():
    result = load("tokens_ausentes.csv", missing_tokens=("NA",), whitespace_as_missing=False)
    texto = result.data["texto"]
    # Só "NA" e a célula totalmente vazia são ausentes; "n/a", "NULL" e "-" permanecem.
    assert texto.isna().sum() == 2
    assert texto.iloc[1] == "n/a"
    assert texto.iloc[4] == "   "


def test_zeros_a_esquerda_sao_preservados():
    result = load("identificadores_com_zeros.csv")
    assert result.data["cpf"].tolist() == ["01234567890", "00098765432"]
    assert result.data["codigo"].tolist() == ["007", "010"]


def test_coluna_unica():
    result = load("coluna_unica.csv")
    assert result.data.shape == (3, 1)


def test_linhas_em_branco_sao_ignoradas():
    result = load("linhas_em_branco.csv")
    assert records(result) == [{"a": "1", "b": "2"}, {"a": "3", "b": "4"}]


def test_excel_primeira_aba_visivel_e_conversao_de_valores():
    result = load("multiplas_abas.xlsx")
    assert result.file_format is FileFormat.XLSX
    assert result.sheet == "Vendas"
    assert records(result) == [
        {
            "pedido": "1",
            "data": "2024-03-15",
            "valor": "1234.5",
            "cep": "01310-100",
            "pago": "TRUE",
        },
        {
            "pedido": "2",
            "data": "2024-03-16 10:30:00",
            "valor": "0.3",  # 0.1 + 0.2 exibido com a precisão do Excel (15 algarismos)
            "cep": "04538-132",
            "pago": "FALSE",
        },
        {"pedido": "3", "data": None, "valor": "10", "cep": "00123-000", "pago": None},
    ]


def test_excel_lista_abas_com_indicacao_de_ocultas():
    sheets = list_excel_sheets((FIXTURES / "multiplas_abas.xlsx").read_bytes())
    assert [(s.name, s.hidden) for s in sheets] == [
        ("Vendas", False),
        ("Clientes", False),
        ("Vazia", False),
        ("Oculta", True),
    ]


def test_excel_ignora_linha_vazia_antes_do_cabecalho_e_remove_as_do_meio():
    result = load("multiplas_abas.xlsx", sheet="Clientes")
    assert records(result) == [{"id": "1", "nome": "Ana"}, {"id": "2", "nome": "Bia"}]
    assert result.empty_rows == 1
    assert "linhas_vazias" in notice_codes(result)


def test_linhas_vazias_mantidas_por_escolha():
    result = load("multiplas_abas.xlsx", sheet="Clientes", drop_empty_rows=False)
    assert records(result) == [
        {"id": "1", "nome": "Ana"},
        {"id": None, "nome": None},
        {"id": "2", "nome": "Bia"},
    ]


# --- Planilhas com título, linhas e colunas vazias -------------------------------------


def test_excel_com_titulo_detecta_cabecalho_e_remove_linhas_vazias():
    result = load("relatorio_com_titulo.xlsx")
    # Linha 1: título mesclado; linha 2: vazia; cabeçalho na linha 3, como no Excel.
    assert result.header_row == 2
    assert result.top_rows[:3] == [
        "JANEIRO",
        "(linha vazia)",
        "data | cliente | valor | observacao",
    ]
    assert list(result.data.columns) == ["data", "cliente", "coluna_3", "valor", "observacao"]
    assert records(result) == [
        {
            "data": "2024-01-05",
            "cliente": "Ana",
            "coluna_3": None,
            "valor": "150",
            "observacao": None,
        },
        {
            "data": "2024-01-12",
            "cliente": "Bia",
            "coluna_3": None,
            "valor": "89.9",
            "observacao": None,
        },
        {
            "data": "2024-01-20",
            "cliente": "Caio",
            "coluna_3": None,
            "valor": "1200.5",
            "observacao": None,
        },
    ]
    assert result.empty_rows == 2  # a linha em branco depois do último registro não é lida
    assert result.empty_columns == ["coluna_3", "observacao"]
    assert {"linhas_acima_do_cabecalho", "linhas_vazias", "colunas_vazias"} <= notice_codes(result)
    title = next(n for n in result.notices if n.code == "linhas_acima_do_cabecalho")
    assert "“JANEIRO”" in title.message
    assert "(linha vazia)" not in title.message


def test_excel_com_titulo_remove_colunas_vazias_por_escolha():
    result = load("relatorio_com_titulo.xlsx", drop_empty_columns=True)
    assert list(result.data.columns) == ["data", "cliente", "valor"]
    assert result.empty_columns == ["coluna_3", "observacao"]


def test_csv_com_titulo_e_registros_intercalados():
    result = load("relatorio_com_titulo.csv")
    assert result.header_row == 2
    assert list(result.data.columns) == ["data", "cliente", "valor", "observacao"]
    assert [r["cliente"] for r in records(result)] == ["Ana", "Bia", "Caio"]
    assert result.empty_rows == 2
    assert result.empty_columns == ["observacao"]
    # Todos os registros têm 4 campos, como o cabeçalho: nenhum é irregular.
    assert "registros_irregulares" not in notice_codes(result)


def test_usuario_escolhe_a_linha_do_cabecalho():
    result = load("relatorio_com_titulo.csv", header_row=0)
    assert list(result.data.columns)[0] == "Relatório de vendas"
    title = next(n for n in result.notices if n.code == "colunas_sem_nome")
    assert title.message


def test_excel_renomeado_para_csv_e_lido_como_excel():
    result = load("excel_renomeado.csv")
    assert result.file_format is FileFormat.XLSX
    assert "extensao_divergente" in notice_codes(result)


# --- Arquivos que devem ser recusados com mensagem clara -------------------------------


@pytest.mark.parametrize(
    ("name", "code", "options"),
    [
        ("vazio.csv", "arquivo_vazio", {}),
        ("binario_disfarcado.csv", "arquivo_binario", {}),
        ("excel_antigo.xls", "xls_antigo", {}),
        ("excel_corrompido.xlsx", "xlsx_corrompido", {}),
        ("com_macro.xlsx", "xlsx_com_macro", {}),
        ("multiplas_abas.xlsx", "aba_vazia", {"sheet": "Vazia"}),
        ("multiplas_abas.xlsx", "aba_inexistente", {"sheet": "Não existe"}),
    ],
)
def test_arquivos_recusados(name, code, options):
    with pytest.raises(IngestionError) as error:
        load(name, **options)
    assert error.value.code == code
    assert error.value.message  # sempre há explicação para o usuário
