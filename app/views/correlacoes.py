"""Correlações: covariância, Pearson e Spearman, com o n de cada par."""

import pandas as pd
import streamlit as st

from alexweb_core.stats import MAX_MATRIX_COLUMNS, CorrelationMethod, pair_stats
from ui.analysis_view import heatmap_chart, heatmap_side, matrix_frame, scatter_chart
from ui.dataset_view import fmt_int
from ui.layout import page_header
from ui.registry import page_by_key
from ui.state import (
    get_correlations,
    get_dataset,
    get_typed,
    is_schema_confirmed,
    quantitative_columns,
)
from ui.stats_view import NOT_APPLICABLE, fmt_measure, fmt_num, schema_notice

TOP_PAIRS = 10

page = page_by_key("correlacoes")
page_header(page)

if get_dataset() is None:
    st.info("Nenhuma base carregada. Importe um arquivo para começar.", icon=":material/upload:")
    st.page_link("views/importacao.py", label="Ir para a Importação", icon=":material/upload_file:")
    st.stop()

schema_notice(is_schema_confirmed())
with st.spinner("Calculando..."):
    available = quantitative_columns()
if len(available) < 2:
    st.info(
        "São necessárias ao menos duas variáveis quantitativas com valores válidos. "
        "Revise os tipos no Data Explorer, se for o caso.",
        icon=":material/info:",
    )
    st.stop()

st.warning(
    "**Correlação não implica causalidade.** Um coeficiente alto indica que duas variáveis "
    "variam juntas, não que uma causa a outra: pode haver uma terceira variável, "
    "coincidência ou viés de seleção. Pearson só capta relações lineares; olhe sempre o "
    "gráfico de dispersão.",
    icon=":material/psychology_alt:",
)

left, right = st.columns([3, 1])
columns = left.multiselect(
    "Variáveis",
    available,
    default=available[:MAX_MATRIX_COLUMNS],
    max_selections=MAX_MATRIX_COLUMNS,
    key="correlation_columns",
)
method = right.radio(
    "Coeficiente",
    list(CorrelationMethod),
    format_func=lambda m: m.label,
    key="correlation_method",
)
if len(columns) < 2:
    st.info("Escolha ao menos duas variáveis.", icon=":material/info:")
    st.stop()

matrix = get_correlations(tuple(columns))
matrix_tab, scatter_tab, cov_tab, n_tab = st.tabs(
    ["Matriz", "Dispersão", "Covariância", "n por par"]
)

with matrix_tab:
    # largura da área: células + rótulos das variáveis + legenda
    with st.container(width=heatmap_side(len(columns)) + 320):
        st.altair_chart(heatmap_chart(matrix, method), width="stretch")
    st.caption(
        f"{method.label}: de −1 (associação negativa perfeita) a 1 (positiva perfeita); 0 "
        "indica ausência de associação "
        + ("linear. " if method is CorrelationMethod.PEARSON else "monotônica. ")
        + "Exclusão par a par: cada célula usa as linhas em que as duas variáveis têm valor. "
        "“indef.” = menos de 3 linhas no par ou variável constante."
    )
    ranking = matrix.ranking(method)
    if not ranking.empty:
        st.markdown("**Pares com maior associação (valor absoluto)**")
        top = ranking.head(TOP_PAIRS)
        st.dataframe(
            pd.DataFrame(
                {
                    "Variável": top["x"],
                    "Com": top["y"],
                    method.label: [fmt_num(v, 3) for v in top["coeficiente"]],
                    "n do par": top["n"].map(fmt_int),
                }
            ),
            hide_index=True,
            width="stretch",
        )
    if len(available) > MAX_MATRIX_COLUMNS:
        st.caption(f"A matriz aceita até {MAX_MATRIX_COLUMNS} variáveis por vez.")

with scatter_tab:
    typed = get_typed().data
    a, b = st.columns(2)
    x_name = a.selectbox("Eixo X", columns, index=0, key="scatter_x")
    y_options = [c for c in columns if c != x_name]
    y_name = b.selectbox("Eixo Y", y_options, index=0, key="scatter_y")
    stats = pair_stats(typed[x_name].rename(x_name), typed[y_name].rename(y_name))
    cols = st.columns(4)
    cols[0].metric("n do par", fmt_int(stats.n))
    cols[1].metric("Pearson", fmt_measure(stats.pearson, 3))
    cols[2].metric("Spearman", fmt_measure(stats.spearman, 3))
    cols[3].metric("Covariância", fmt_measure(stats.covariance))
    reasons = {m.reason for m in (stats.pearson, stats.covariance) if not m.applicable}
    for reason in reasons:
        st.caption(f"Indefinido: {reason}.")
    if stats.n:
        chart, sampled = scatter_chart(typed[x_name].rename(x_name), typed[y_name].rename(y_name))
        st.altair_chart(chart, width="stretch")
        if sampled:
            st.caption(
                "O gráfico mostra uma amostra fixa de 5.000 pontos; os coeficientes usam todos."
            )
    st.caption(
        "Dica: abra o exemplo do quarteto de Anscombe. Os quatro pares (x1, y1) a (x4, y4) "
        "têm o mesmo Pearson (0,816) e formas completamente diferentes."
    )

with cov_tab:
    st.dataframe(matrix_frame(matrix.covariance), hide_index=True, width="stretch")
    st.caption(
        "Covariância amostral (divisor n − 1), par a par. Depende das unidades das "
        "variáveis, por isso não serve para comparar a força das associações; na diagonal, "
        "a variância de cada variável."
    )

with n_tab:
    st.dataframe(matrix_frame(matrix.n), hide_index=True, width="stretch")
    st.caption(
        "Linhas em que as duas variáveis têm valor válido; na diagonal, o n válido da "
        f"variável. Pares com n menor que 3 ficam indefinidos ({NOT_APPLICABLE})."
    )
