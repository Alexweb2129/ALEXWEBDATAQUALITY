"""Testes unitários das funções de importação."""

import datetime as dt
import io
import time
import zipfile

import pandas as pd
import pytest

from alexweb_core.config import ImportLimits
from alexweb_core.ingestion import ImportOptions, IngestionError, detect_format, load_file
from alexweb_core.ingestion.excel_reader import cell_to_text, check_xlsx_safety
from alexweb_core.ingestion.headers import normalize_headers
from alexweb_core.ingestion.missing import apply_missing_tokens
from alexweb_core.ingestion.text import decode_text, detect_delimiter, detect_encoding

# --- Codificação -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ("ação".encode(), "utf-8"),
        ("ação".encode("utf-8-sig"), "utf-8-sig"),
        ("ação".encode("utf-16"), "utf-16"),
        ("ação".encode("cp1252"), "cp1252"),
        (b"apenas ascii", "utf-8"),
        # 0x81 não existe no Windows-1252: só o Latin-1 decodifica.
        (b"valor \x81", "latin-1"),
    ],
)
def test_detect_encoding(data, expected):
    assert detect_encoding(data).encoding == expected


def test_decode_text_com_codificacao_errada_gera_erro_explicativo():
    with pytest.raises(IngestionError) as error:
        decode_text("ação".encode("cp1252"), "utf-8")
    assert error.value.code == "codificacao_invalida"


def test_decode_text_remove_bom():
    assert decode_text("x;y".encode("utf-8-sig"), "utf-8") == "x;y"


# --- Separador -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a;b;c\n1;2;3\n", ";"),
        ("a,b,c\n1,2,3\n", ","),
        ("a\tb\n1\t2\n", "\t"),
        ("a|b\n1|2\n", "|"),
        # Vírgula decimal brasileira não engana a detecção.
        ("nome;valor;taxa\nA;1,5;2,5\nB;3,5;4,5\n", ";"),
        # Vírgulas dentro de aspas não contam como separador.
        ('nome,obs\nAna,"a, b, c"\nBia,"d, e"\n', ","),
    ],
)
def test_detect_delimiter(text, expected):
    assert detect_delimiter(text).delimiter == expected


def test_detect_delimiter_mede_consistencia():
    guess = detect_delimiter("a;b\n1;2\n3;4\n5\n")
    assert guess.fields == 2
    assert guess.consistency == pytest.approx(3 / 4)


def test_detect_delimiter_coluna_unica():
    guess = detect_delimiter("cidade\nRecife\nNatal\n")
    assert guess.fields == 1


# --- Cabeçalho -------------------------------------------------------------------------


def test_normalize_headers():
    names, notices = normalize_headers(["id", " nome ", None, "id", "", "id"])
    assert names == ["id", "nome", "coluna_3", "id_2", "coluna_5", "id_3"]
    assert {n.code for n in notices} == {
        "colunas_sem_nome",
        "colunas_duplicadas",
        "espacos_no_cabecalho",
    }


def test_normalize_headers_evita_colisao_com_sufixo_existente():
    names, _ = normalize_headers(["a", "a_2", "a"])
    assert names == ["a", "a_2", "a_3"]


def test_normalize_headers_sem_problemas_nao_gera_avisos():
    assert normalize_headers(["a", "b"]) == (["a", "b"], [])


# --- Valores ausentes ------------------------------------------------------------------


def test_apply_missing_tokens_ignora_caixa_e_espacos_nas_pontas():
    frame = pd.DataFrame({"x": [" NULL ", "Null", "ok", None, "  "]}, dtype=object)
    result, counts = apply_missing_tokens(frame, ["null"])
    assert result["x"].isna().tolist() == [True, True, False, True, True]
    assert result["x"].iloc[2] == "ok"
    assert counts == {"(vazio)": 2, "null": 2}
    assert str(result["x"].dtype) == "string"


def test_apply_missing_tokens_nao_altera_a_base_original():
    frame = pd.DataFrame({"x": ["NA", "1"]}, dtype=object)
    apply_missing_tokens(frame, ["NA"])
    assert frame["x"].tolist() == ["NA", "1"]


# --- Conversão de células do Excel -----------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        ("007", "007"),
        ("", None),
        (True, "TRUE"),
        (False, "FALSE"),
        (42, "42"),
        (12345678901, "12345678901"),
        (1234.5, "1234.5"),
        (3.0, "3"),
        (0.1 + 0.2, "0.3"),
        (dt.date(2024, 1, 31), "2024-01-31"),
        (dt.datetime(2024, 1, 31), "2024-01-31"),
        (dt.datetime(2024, 1, 31, 8, 5, 9), "2024-01-31 08:05:09"),
        (dt.time(14, 30), "14:30:00"),
    ],
)
def test_cell_to_text(value, expected):
    assert cell_to_text(value) == expected


# --- Formato e limites -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("dados.pdf", "formato_nao_suportado"),
        ("dados.xlsm", "formato_nao_suportado"),
        ("dados.xls", "xls_antigo"),
        ("dados.xlsx", "xlsx_corrompido"),  # extensão de Excel, conteúdo de texto
    ],
)
def test_detect_format_recusa_formatos(name, code):
    with pytest.raises(IngestionError) as error:
        detect_format(name, b"a;b\n1;2\n")
    assert error.value.code == code


def test_limite_de_tamanho():
    with pytest.raises(IngestionError) as error:
        detect_format("a.csv", b"x" * 101, ImportLimits(max_file_bytes=100))
    assert error.value.code == "arquivo_grande"


def test_limite_de_linhas_csv():
    data = "a\n" + "1\n" * 11
    limits = ImportLimits(max_rows=10)
    with pytest.raises(IngestionError) as error:
        load_file("a.csv", data.encode(), limits=limits)
    assert error.value.code == "linhas_demais"
    assert load_file("a.csv", ("a\n" + "1\n" * 10).encode(), limits=limits).n_rows == 10


def test_limite_de_colunas_csv():
    with pytest.raises(IngestionError) as error:
        load_file("a.csv", b"a;b;c\n1;2;3\n", limits=ImportLimits(max_columns=2))
    assert error.value.code == "colunas_demais"


def _xlsx(rows: list[list]) -> bytes:
    from openpyxl import Workbook

    workbook = Workbook()
    for row in rows:
        workbook.active.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_limite_de_linhas_excel():
    data = _xlsx([["a"]] + [[i] for i in range(11)])
    with pytest.raises(IngestionError) as error:
        load_file("a.xlsx", data, limits=ImportLimits(max_rows=10))
    assert error.value.code == "linhas_demais"


def test_zip_bomb_e_recusado_antes_de_abrir():
    """Um arquivo pequeno que se expande muito é recusado sem ser descompactado."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/workbook.xml", "<workbook/>")
        archive.writestr("xl/worksheets/sheet1.xml", b"0" * 2_000_000)
    data = buffer.getvalue()
    assert len(data) < 20_000
    with pytest.raises(IngestionError) as error:
        check_xlsx_safety(data, ImportLimits(max_uncompressed_bytes=1_000_000))
    assert error.value.code == "xlsx_descompactado_grande"


def _xlsx_com_planilha(sheet_xml: str) -> bytes:
    """Gera um .xlsx válido e substitui o XML da primeira aba pelo conteúdo informado."""
    original = io.BytesIO(_xlsx([["a"], ["x"]]))
    output = io.BytesIO()
    with zipfile.ZipFile(original) as source, zipfile.ZipFile(output, "w") as target:
        for item in source.infolist():
            content = source.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                content = sheet_xml.encode()
            target.writestr(item, content)
    return output.getvalue()


_NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def _planilha_com_dtd(dtd: str, entity: str) -> str:
    return (
        f'<?xml version="1.0"?><!DOCTYPE w [{dtd}]><worksheet {_NS}><sheetData>'
        '<row r="1"><c r="A1" t="inlineStr"><is><t>a</t></is></c></row>'
        f'<row r="2"><c r="A2" t="inlineStr"><is><t>&{entity};</t></is></c></row>'
        "</sheetData></worksheet>"
    )


def test_billion_laughs_e_recusado_sem_expandir_entidades():
    """Entidades aninhadas que se expandiriam para ~3 GB de texto."""
    dtd = '<!ENTITY lol "lol">' + "".join(
        f'<!ENTITY lol{i} "{("&lol;" if i == 1 else f"&lol{i - 1};") * 10}">' for i in range(1, 10)
    )
    data = _xlsx_com_planilha(_planilha_com_dtd(dtd, "lol9"))
    started = time.perf_counter()
    with pytest.raises(IngestionError):
        load_file("a.xlsx", data)
    assert time.perf_counter() - started < 2


def test_xxe_nao_le_arquivos_do_servidor():
    """Entidade externa que tentaria incluir um arquivo do sistema."""
    dtd = '<!ENTITY xxe SYSTEM "file:///etc/passwd">'
    data = _xlsx_com_planilha(_planilha_com_dtd(dtd, "xxe"))
    try:
        result = load_file("a.xlsx", data)
    except IngestionError:
        return
    assert "root:" not in result.data.to_string()


def test_celulas_mescladas_geram_aviso():
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["regiao", "valor"])
    sheet.append(["Sul", 1])
    sheet.append([None, 2])
    sheet.merge_cells("A2:A3")
    buffer = io.BytesIO()
    workbook.save(buffer)
    result = load_file("a.xlsx", buffer.getvalue())
    assert "celulas_mescladas" in {n.code for n in result.notices}
    assert result.data["regiao"].isna().tolist() == [False, True]


def test_opcoes_do_usuario_prevalecem_sobre_a_deteccao():
    data = "a;b\n1;2\n".encode("cp1252")
    result = load_file("a.csv", data, ImportOptions(encoding="latin-1", delimiter=","))
    assert result.encoding.encoding == "latin-1"
    assert list(result.data.columns) == ["a;b"]
