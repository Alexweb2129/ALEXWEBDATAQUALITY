"""Estatística Descritiva: visão geral das variáveis por natureza e detalhe de cada uma."""

import streamlit as st

from alexweb_core.schema import StatKind
from ui.layout import page_header
from ui.registry import page_by_key
from ui.state import get_dataset, get_profiles, is_schema_confirmed
from ui.stats_view import (
    column_view,
    numeric_overview,
    schema_notice,
    temporal_view,
)

QUALITATIVE = (StatKind.NOMINAL, StatKind.ORDINAL, StatKind.BINARY)

page = page_by_key("estatistica")
page_header(page)

if get_dataset() is None:
    st.info("Nenhuma base carregada. Importe um arquivo para começar.", icon=":material/upload:")
    st.page_link("views/importacao.py", label="Ir para a Importação", icon=":material/upload_file:")
    st.stop()

schema_notice(is_schema_confirmed())
with st.spinner("Calculando as estatísticas..."):
    profiles = list(get_profiles().values())

quantitative = [p for p in profiles if p.numeric is not None]
qualitative = [p for p in profiles if p.stat_kind in QUALITATIVE and p.frequencies is not None]
temporal = [p for p in profiles if p.time is not None]
others = [
    p for p in profiles if p not in quantitative and p not in qualitative and p not in temporal
]

tabs = st.tabs(
    [
        f"Quantitativas ({len(quantitative)})",
        f"Qualitativas ({len(qualitative)})",
        f"Temporais ({len(temporal)})",
        f"Demais colunas ({len(others)})",
    ]
)

with tabs[0]:
    if not quantitative:
        st.caption("Nenhuma variável quantitativa com valores válidos no esquema atual.")
    else:
        st.dataframe(numeric_overview(quantitative), hide_index=True, width="stretch")
        st.caption(
            "Ausentes excluídos dos cálculos; desvio-padrão amostral (n − 1); quartis por "
            "interpolação linear (como QUARTIL.INC do Excel); CV só com valores positivos; "
            "assimetria G1 e curtose de excesso G2. “—” indica medida não aplicável: o "
            "motivo aparece no detalhe da variável."
        )
        chosen = st.selectbox(
            "Detalhar variável", [p.name for p in quantitative], key="stats_quant_column"
        )
        column_view(next(p for p in quantitative if p.name == chosen))

with tabs[1]:
    if not qualitative:
        st.caption("Nenhuma variável qualitativa no esquema atual.")
    else:
        chosen = st.selectbox(
            "Detalhar variável", [p.name for p in qualitative], key="stats_qual_column"
        )
        column_view(next(p for p in qualitative if p.name == chosen))

with tabs[2]:
    if not temporal:
        st.caption("Nenhuma variável temporal no esquema atual.")
    for p in temporal:
        st.markdown(f"**{p.name}**")
        temporal_view(p)

with tabs[3]:
    if not others:
        st.caption("Todas as colunas foram analisadas nas outras abas.")
    else:
        st.caption(
            "Identificadores, textos livres, colunas constantes ou vazias: medidas como média "
            "ou moda não se aplicam a elas."
        )
        chosen = st.selectbox("Coluna", [p.name for p in others], key="stats_other_column")
        column_view(next(p for p in others if p.name == chosen))
