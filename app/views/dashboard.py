"""Dashboard: visão geral da base ativa, com o Data Quality Score e os principais problemas."""

from collections import Counter

import altair as alt
import pandas as pd
import streamlit as st

from ui.dataset_view import fmt_int
from ui.layout import page_header, roadmap
from ui.quality_view import dqs_panel, findings_table
from ui.registry import page_by_key
from ui.state import get_dataset, get_quality, get_schema, is_schema_confirmed
from ui.stats_view import BAR_COLOR, fmt_pct, schema_notice, style_chart

TOP_FINDINGS = 5
MANUAL_URL = "https://github.com/Alexweb2129/ALEXWEBDATAQUALITY/blob/main/docs/manual.md"

page = page_by_key("dashboard")
page_header(page)

dataset = get_dataset()
if dataset is None:
    st.markdown(
        "Importe uma base CSV ou Excel para ver aqui o diagnóstico: tipos das variáveis, "
        "valores ausentes, registros duplicados e o **Data Quality Score**. Sem um arquivo "
        "à mão, use uma das bases de exemplo da Importação."
    )
    st.page_link("views/importacao.py", label="Ir para a Importação", icon=":material/upload_file:")
    st.page_link(MANUAL_URL, label="Manual de uso: passo a passo", icon=":material/menu_book:")
    roadmap()
    st.stop()

schema_notice(is_schema_confirmed())
with st.spinner("Avaliando a base..."):
    report = get_quality()
schema = get_schema()

cells = report.n_rows * report.n_columns
missing = int(report.missing.by_column["ausentes"].sum())
unique = report.dimensions["unicidade"]
cols = st.columns(4)
cols[0].metric("Registros", fmt_int(report.n_rows))
cols[1].metric("Variáveis", fmt_int(report.n_columns))
cols[2].metric(
    "Valores ausentes",
    f"{fmt_int(missing)} ({fmt_pct(missing / cells) if cells else '—'})",
    help="Células ausentes e percentual sobre o total de células.",
)
cols[3].metric(
    "Repetições de chave" if report.uniqueness.key else "Registros duplicados",
    fmt_int(unique.affected),
    help="Registros que repetem um registro anterior (sem contar a primeira ocorrência).",
)

dqs_panel(report)

left, right = st.columns([2, 3])
with left:
    st.markdown("**Variáveis por natureza estatística**")
    kinds = Counter(str(column.stat_kind) for column in schema)
    data = pd.DataFrame({"natureza": list(kinds), "variaveis": list(kinds.values())})
    chart = (
        alt.Chart(data)
        .mark_bar(color=BAR_COLOR)
        .encode(
            y=alt.Y("natureza:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
            x=alt.X("variaveis:Q", title="Variáveis", axis=alt.Axis(tickMinStep=1)),
            tooltip=[
                alt.Tooltip("natureza:N", title="Natureza"),
                alt.Tooltip("variaveis:Q", title="Variáveis"),
            ],
        )
    )
    st.altair_chart(style_chart(chart).properties(height=34 * len(data) + 40), width="stretch")
with right:
    st.markdown("**Principais problemas**")
    findings_table(report.findings, limit=TOP_FINDINGS)
    st.page_link("views/qualidade.py", label="Ver a avaliação completa", icon=":material/verified:")

with st.expander("Roteiro de desenvolvimento"):
    roadmap()
