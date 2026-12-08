"""Gera os arquivos de teste da importação em tests/fixtures/importacao/.

Cada arquivo representa uma situação real (ou problemática) de importação. O resultado
esperado de cada um está descrito em tests/fixtures/importacao/README.md e verificado
em tests/test_ingestion_fixtures.py.

Uso, a partir da raiz do repositório:

    python scripts/gerar_fixtures_importacao.py

Todos os dados são fictícios.
"""

import datetime as dt
import io
import zipfile
from pathlib import Path

from openpyxl import Workbook

DESTINO = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "importacao"


def texto(nome: str, conteudo: str, codificacao: str = "utf-8") -> None:
    (DESTINO / nome).write_bytes(conteudo.encode(codificacao))


def gerar_csvs() -> None:
    texto("utf8_virgula.csv", "id,cidade,valor\n1,São Paulo,10.5\n2,Recife,20\n3,Curitiba,7.25\n")
    texto(
        "latin1_ponto_virgula.csv",
        "código;descrição;preço\n001;Ação promocional;1.234,56\n002;Caminhão;99,90\n",
        "cp1252",
    )
    texto(
        "utf8_bom_ponto_virgula.csv",
        "nome;idade\nJoão;30\nMaria;25\n",
        "utf-8-sig",
    )
    texto("tabulacao.tsv", "produto\tqtd\nCaneta\t10\nLápis\t5\n")
    texto("barra_vertical.txt", "a|b|c\n1|2|3\n4|5|6\n")
    texto(
        "aspas_com_separador.csv",
        'id;observacao;valor\n1;"Contém ; ponto e vírgula";10\n'
        '2;"Texto com\nquebra de linha";20\n3;"Aspas ""duplas"" internas";30\n',
    )
    texto(
        "cabecalho_problematico.csv",
        "nome; idade ;;nome;\nAna;30;x;Silva;y\nBia;25;z;Souza;w\n",
    )
    texto("so_cabecalho.csv", "id;nome;valor\n")
    texto("vazio.csv", "")
    texto(
        "registros_irregulares.csv",
        "a;b;c\n1;2;3\n4;5\n6;7;8;9\n10;11;12\n",
    )
    texto(
        "tokens_ausentes.csv",
        "id;texto\n1;NA\n2;n/a\n3;NULL\n4;-\n5;   \n6;\n7;None\n8;nan\n9;valor\n10;-5\n",
    )
    texto(
        "identificadores_com_zeros.csv",
        "cpf;cep;codigo\n01234567890;01310-100;007\n00098765432;04538-132;010\n",
    )
    texto("coluna_unica.csv", "cidade\nSão Paulo\nRio de Janeiro\nBelo Horizonte\n")
    texto("linhas_em_branco.csv", "a;b\n1;2\n\n3;4\n\n")
    (DESTINO / "binario_disfarcado.csv").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" * 4)
    (DESTINO / "excel_antigo.xls").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 504)


def pasta_de_trabalho() -> Workbook:
    wb = Workbook()
    vendas = wb.active
    vendas.title = "Vendas"
    vendas.append(["pedido", "data", "valor", "cep", "pago"])
    vendas.append([1, dt.date(2024, 3, 15), 1234.5, "01310-100", True])
    vendas.append([2, dt.datetime(2024, 3, 16, 10, 30), 0.1 + 0.2, "04538-132", False])
    vendas.append([3, None, 10, "00123-000", None])

    clientes = wb.create_sheet("Clientes")
    clientes.append([None])  # linha vazia antes do cabeçalho
    clientes.append(["id", "nome"])
    clientes.append([1, "Ana"])
    clientes.append([None, None])  # linha vazia entre registros (mantida)
    clientes.append([2, "Bia"])

    wb.create_sheet("Vazia")
    oculta = wb.create_sheet("Oculta")
    oculta.append(["x"])
    oculta.append([1])
    oculta.sheet_state = "hidden"
    return wb


def gerar_xlsx() -> None:
    pasta_de_trabalho().save(DESTINO / "multiplas_abas.xlsx")

    buffer = io.BytesIO()
    pasta_de_trabalho().save(buffer)
    conteudo = buffer.getvalue()
    (DESTINO / "excel_corrompido.xlsx").write_bytes(conteudo[: len(conteudo) // 2])
    (DESTINO / "excel_renomeado.csv").write_bytes(conteudo)

    # Pasta de trabalho com projeto VBA embutido (simula um arquivo com macros).
    com_macro = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(conteudo)) as origem,
        zipfile.ZipFile(com_macro, "w", zipfile.ZIP_DEFLATED) as destino,
    ):
        for item in origem.infolist():
            destino.writestr(item, origem.read(item.filename))
        destino.writestr("xl/vbaProject.bin", b"macro ficticia")
    (DESTINO / "com_macro.xlsx").write_bytes(com_macro.getvalue())


def gerar_planilhas_com_titulo() -> None:
    """Planilhas montadas para leitura humana: título acima da tabela, linhas em branco
    entre os registros e colunas vazias (uma com nome, outra só de espaçamento)."""
    wb = Workbook()
    aba = wb.active
    aba.title = "Janeiro"
    aba["A1"] = "JANEIRO"
    aba.merge_cells("A1:E1")
    # Linha 2 em branco; cabeçalho na linha 3. A coluna C não tem nome nem valores.
    aba.append([])
    aba.append(["data", "cliente", None, "valor", "observacao"])
    registros = [
        (dt.datetime(2024, 1, 5), "Ana", 150.0),
        (dt.datetime(2024, 1, 12), "Bia", 89.9),
        (dt.datetime(2024, 1, 20), "Caio", 1200.5),
    ]
    for data, cliente, valor in registros:
        aba.append([data, cliente, None, valor, None])
        aba.append([])  # linha em branco entre os registros
    wb.save(DESTINO / "relatorio_com_titulo.xlsx")

    texto(
        "relatorio_com_titulo.csv",
        "Relatório de vendas;;;\n"
        "Emitido em 05/02/2024;;;\n"
        "data;cliente;valor;observacao\n"
        "05/01/2024;Ana;150,00;\n"
        ";;;\n"
        "12/01/2024;Bia;89,90;\n"
        ";;;\n"
        "20/01/2024;Caio;1.200,50;\n",
    )


if __name__ == "__main__":
    DESTINO.mkdir(parents=True, exist_ok=True)
    gerar_csvs()
    gerar_xlsx()
    gerar_planilhas_com_titulo()
    print(f"Arquivos gerados em {DESTINO}")
