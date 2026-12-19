"""Importação de Dados: leitura de CSV e Excel com confirmação do usuário."""

import hashlib

import streamlit as st

from alexweb_core.config import DEFAULT_LIMITS, DEFAULT_MISSING_TOKENS
from alexweb_core.datasets import SAMPLE_DATASETS
from alexweb_core.ingestion import (
    DELIMITER_LABELS,
    ENCODING_LABELS,
    FileFormat,
    ImportOptions,
    ImportResult,
    IngestionError,
    detect_format,
    inspect_csv,
    list_excel_sheets,
    load_file,
)
from ui.dataset_view import dataset_details, fmt_int, import_summary
from ui.layout import page_header
from ui.registry import page_by_key
from ui.state import get_dataset, set_dataset

AUTOMATIC = "auto"
_SAMPLE_KEY = "_sample_file"


def _read_options(file_format: FileFormat, data: bytes, file_key: str) -> ImportOptions:
    """Exibe as opções de leitura e devolve as escolhas do usuário."""
    with st.expander("Opções de leitura", expanded=False):
        encoding = delimiter = sheet = None
        if file_format is FileFormat.CSV:
            detected_encoding, detected_delimiter = inspect_csv(data)
            encodings = list(ENCODING_LABELS)
            if detected_encoding.encoding not in encodings:
                encodings.insert(0, detected_encoding.encoding)
            col_enc, col_sep = st.columns(2)
            encoding = col_enc.selectbox(
                "Codificação",
                encodings,
                index=encodings.index(detected_encoding.encoding),
                format_func=lambda e: ENCODING_LABELS.get(e, e),
                key=f"enc_{file_key}",
                help=f"Detectada automaticamente: {detected_encoding.reason}.",
            )
            delimiter = col_sep.selectbox(
                "Separador",
                list(DELIMITER_LABELS),
                index=list(DELIMITER_LABELS).index(detected_delimiter.delimiter),
                format_func=DELIMITER_LABELS.get,
                key=f"sep_{file_key}",
                help=(
                    "Detectado automaticamente: "
                    f"{detected_delimiter.consistency:.0%} dos registros da amostra "
                    f"têm {detected_delimiter.fields} campo(s)."
                ),
            )
        else:
            sheets = list_excel_sheets(data)
            default = next((i for i, s in enumerate(sheets) if not s.hidden), 0)
            sheet = st.selectbox(
                "Aba",
                [s.name for s in sheets],
                index=default,
                format_func=lambda name: (
                    f"{name} (oculta)" if any(s.name == name and s.hidden for s in sheets) else name
                ),
                key=f"sheet_{file_key}",
            )

        tokens = st.multiselect(
            "Textos tratados como valor ausente",
            options=list(DEFAULT_MISSING_TOKENS),
            default=list(DEFAULT_MISSING_TOKENS),
            accept_new_options=True,
            key=f"tokens_{file_key}",
            help="A comparação ignora maiúsculas, minúsculas e espaços nas pontas. "
            "Digite para acrescentar outros textos.",
        )
        whitespace = st.checkbox(
            "Considerar células com apenas espaços como ausentes",
            value=True,
            key=f"ws_{file_key}",
        )
    structure_key = f"{file_key}_{encoding}_{delimiter}_{sheet}"
    header_choice = st.session_state.get(f"header_{structure_key}", AUTOMATIC)
    return ImportOptions(
        encoding=encoding,
        delimiter=delimiter,
        sheet=sheet,
        missing_tokens=tuple(tokens),
        whitespace_as_missing=whitespace,
        header_row=None if header_choice == AUTOMATIC else header_choice,
        drop_empty_rows=st.session_state.get(f"droprows_{structure_key}", True),
        drop_empty_columns=st.session_state.get(f"dropcols_{structure_key}", False),
    )


def _structure_options(result: ImportResult, options: ImportOptions, file_key: str) -> None:
    """Linha do cabeçalho e linhas/colunas vazias.

    Exibida depois da leitura, porque as opções dependem do conteúdo do arquivo. As
    escolhas ficam no estado da sessão e são aplicadas na leitura seguinte.
    """
    structure_key = f"{file_key}_{options.encoding}_{options.delimiter}_{options.sheet}"
    found = result.header_row > 0 or result.empty_rows or result.empty_columns
    with st.expander("Estrutura da tabela", expanded=bool(found), icon=":material/table_rows:"):
        choices = [AUTOMATIC, *range(len(result.top_rows))]

        def describe(choice: object) -> str:
            if choice == AUTOMATIC:
                return "Detectar automaticamente"
            return f"Linha {choice + 1}: {result.top_rows[choice]}"

        st.selectbox(
            "Linha do cabeçalho",
            choices,
            key=f"header_{structure_key}",
            format_func=describe,
            help="Linha com os nomes das colunas. As linhas acima dela são desconsideradas. "
            "A detecção automática procura, entre as 20 primeiras linhas, a primeira com "
            "pelo menos metade das colunas preenchidas e formada principalmente por textos.",
        )
        st.caption(f"Cabeçalho em uso: linha {result.header_row + 1}.")
        left, right = st.columns(2)
        left.checkbox(
            "Remover linhas totalmente vazias",
            value=True,
            key=f"droprows_{structure_key}",
            help=f"Encontradas: {fmt_int(result.empty_rows)}.",
        )
        right.checkbox(
            "Remover colunas totalmente vazias",
            value=False,
            key=f"dropcols_{structure_key}",
            help=f"Encontradas: {fmt_int(len(result.empty_columns))}. Uma coluna vazia também é "
            "uma informação de qualidade (completude); remova só se for espaçamento.",
        )


def _load_cached(name: str, data: bytes, options: ImportOptions, key: str) -> ImportResult:
    """Evita reler o arquivo a cada interação, guardando só o último resultado da sessão."""
    cache = st.session_state.get("_import_cache")
    if cache and cache[0] == key:
        return cache[1]
    result = load_file(name, data, options)
    st.session_state["_import_cache"] = (key, result)
    return result


page = page_by_key("importacao")
page_header(page)

uploaded = st.file_uploader(
    "Selecione um arquivo CSV ou Excel",
    type=["csv", "txt", "tsv", "xlsx", "xls", "xlsm"],
    help=f"Tamanho máximo: {DEFAULT_LIMITS.max_file_bytes // 1024 // 1024} MB · "
    f"até {fmt_int(DEFAULT_LIMITS.max_rows)} registros e "
    f"{DEFAULT_LIMITS.max_columns} colunas.",
)
st.caption(
    "O arquivo é processado apenas na memória desta sessão e não é armazenado. "
    "Evite enviar dados pessoais ou confidenciais."
)

with st.expander("Sem um arquivo à mão? Use uma base de exemplo", icon=":material/science:"):
    st.caption(
        "Bases geradas pelo próprio aplicativo, sem dados reais. A de vendas tem problemas "
        "de qualidade conhecidos (ausentes, data inexistente, valores extremos, duplicatas)."
    )
    sample = st.selectbox(
        "Base de exemplo",
        list(SAMPLE_DATASETS),
        format_func=lambda name: SAMPLE_DATASETS[name][0],
    )
    if st.button("Abrir exemplo", icon=":material/folder_open:"):
        st.session_state[_SAMPLE_KEY] = (sample, SAMPLE_DATASETS[sample][1]())

active = get_dataset()

if uploaded is not None:
    st.session_state.pop(_SAMPLE_KEY, None)
    source = (uploaded.name, uploaded.getvalue())
else:
    source = st.session_state.get(_SAMPLE_KEY)

if source is None:
    if active:
        st.info(
            f"Base ativa: **{active.file_name}** ({fmt_int(active.n_rows)} registros, "
            f"{fmt_int(active.n_columns)} colunas). Envie outro arquivo para substituí-la."
        )
    st.stop()

file_name, data = source
file_key = hashlib.sha256(data).hexdigest()[:16]
if uploaded is None:
    st.info(f"Base de exemplo: **{file_name}**.", icon=":material/science:")

try:
    file_format = detect_format(file_name, data)
    options = _read_options(file_format, data, file_key)
    with st.spinner("Lendo o arquivo..."):
        result = _load_cached(file_name, data, options, f"{file_key}:{options!r}")
except IngestionError as error:
    st.error(error.message, icon=":material/error:")
    st.stop()

for notice in result.notices:
    st.warning(notice.message, icon=":material/warning:")
_structure_options(result, options, file_key)

import_summary(result)
dataset_details(result)

is_active = active is not None and active is result
if is_active:
    st.success("Esta é a base ativa nas análises.", icon=":material/check_circle:")
elif st.button("Usar esta base nas análises", type="primary", icon=":material/check:"):
    set_dataset(result)
    st.rerun()
