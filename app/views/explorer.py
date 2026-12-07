"""Data Explorer: esquema da base (v0.2) e, na v0.3, perfil individual das colunas."""

import streamlit as st

from ui.layout import page_header
from ui.registry import page_by_key
from ui.schema_view import schema_editor, typed_preview
from ui.state import get_dataset, get_schema

page = page_by_key("explorer")
page_header(page)

dataset = get_dataset()
if dataset is None:
    st.info("Nenhuma base carregada. Importe um arquivo para começar.", icon=":material/upload:")
    st.page_link("views/importacao.py", label="Ir para a Importação", icon=":material/upload_file:")
    st.stop()

with st.spinner("Reconhecendo os tipos das colunas..."):
    schema = get_schema()

schema_tab, typed_tab, profile_tab = st.tabs(["Esquema", "Base tipada", "Perfil das colunas"])
with schema_tab:
    schema_editor(dataset, schema)
with typed_tab:
    typed_preview(schema)
with profile_tab:
    st.info(
        "O perfil individual de cada coluna, com histogramas, boxplots e frequências, "
        "chega na versão **v0.3**.",
        icon=":material/construction:",
    )
