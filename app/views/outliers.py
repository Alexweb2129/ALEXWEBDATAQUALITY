"""Outliers: potenciais valores atípicos por IQR, z-score e z-score robusto, sem remoção."""

import pandas as pd
import streamlit as st

from alexweb_core.stats import OutlierMethod, check_threshold, compare_methods, outlier_overview
from ui.analysis_view import comparison_frame, outlier_chart, sample_points
from ui.dataset_view import fmt_int
from ui.layout import page_header
from ui.registry import page_by_key
from ui.state import (
    get_dataset,
    get_outlier_thresholds,
    get_typed,
    is_schema_confirmed,
    quantitative_columns,
    set_outlier_thresholds,
)
from ui.stats_view import NOT_APPLICABLE, fmt_num, fmt_pct, schema_notice

MAX_LISTED = 500


def fmt_threshold(value: float) -> str:
    return f"{value:g}".replace(".", ",")


page = page_by_key("outliers")
page_header(page)

if get_dataset() is None:
    st.info("Nenhuma base carregada. Importe um arquivo para começar.", icon=":material/upload:")
    st.page_link("views/importacao.py", label="Ir para a Importação", icon=":material/upload_file:")
    st.stop()

schema_notice(is_schema_confirmed())
with st.spinner("Calculando..."):
    columns = quantitative_columns()
if not columns:
    st.info(
        "Nenhuma variável quantitativa com valores válidos no esquema atual. Os métodos de "
        "valores atípicos só se aplicam a variáveis quantitativas.",
        icon=":material/info:",
    )
    st.stop()

st.caption(
    "Os métodos apenas **sinalizam** potenciais valores atípicos: nada é removido nem "
    "alterado. Um valor sinalizado pode ser um erro de digitação ou um caso legítimo e "
    "raro; a decisão é de quem conhece os dados."
)

thresholds = get_outlier_thresholds()
with st.expander("Limiares dos métodos"), st.form("outlier_thresholds_form", border=False):
    cols = st.columns(3)
    chosen = {
        m: cols[i].number_input(
            f"{m.label}",
            min_value=0.1,
            max_value=100.0,
            value=float(thresholds[m]),
            step=0.1,
            format="%.2f",
            key=f"threshold_{m.value}",
            help={
                OutlierMethod.IQR: "k em [Q1 − k·IQR ; Q3 + k·IQR]. Padrão de Tukey: 1,5.",
                OutlierMethod.ZSCORE: "Sinaliza |z| acima do limiar. Padrão: 3.",
                OutlierMethod.ROBUST: "Sinaliza |M| acima do limiar. Padrão de Iglewicz "
                "e Hoaglin: 3,5.",
            }[m],
        )
        for i, m in enumerate(OutlierMethod)
    }
    left, right = st.columns(2)
    if left.form_submit_button("Aplicar limiares", type="primary"):
        errors = [e for m, v in chosen.items() if (e := check_threshold(m, v))]
        if errors:
            st.error(errors[0])
        else:
            set_outlier_thresholds(chosen)
            st.rerun()
    if right.form_submit_button("Voltar aos padrões"):
        set_outlier_thresholds({m: m.default_threshold for m in OutlierMethod})
        for m in OutlierMethod:
            st.session_state.pop(f"threshold_{m.value}", None)
        st.rerun()

typed = get_typed().data
overview_tab, detail_tab = st.tabs(["Visão geral", "Detalhe por variável"])

with overview_tab:
    table = outlier_overview(typed[columns], thresholds)
    shown = pd.DataFrame(
        {
            "Variável": table["coluna"],
            "n válido": table["n_valido"].map(fmt_int),
            **{
                f"{m.label} ({fmt_threshold(thresholds[m])})": table[m.value].map(
                    lambda v: NOT_APPLICABLE if pd.isna(v) else fmt_int(int(v))
                )
                for m in OutlierMethod
            },
        }
    )
    st.dataframe(shown, hide_index=True, width="stretch")
    st.caption(
        "Quantidade de potenciais valores atípicos por método. “—” indica que o método não se "
        "aplica à variável (por exemplo, z-score com n ≤ 10 ou MAD igual a zero): o motivo "
        "aparece no detalhe. Métodos diferentes podem discordar, e isso é informativo."
    )

with detail_tab:
    left, right = st.columns([2, 3])
    column = left.selectbox("Variável", columns, key="outlier_column")
    method = right.radio(
        "Método",
        list(OutlierMethod),
        format_func=lambda m: m.label,
        horizontal=True,
        key="outlier_method",
    )
    values = typed[column]
    results = compare_methods(values, thresholds)
    result = next(r for r in results if r.method is method)

    if not result.applicable:
        st.warning(
            f"{method.label} não se aplica a **{column}**: {result.reason}.",
            icon=":material/block:",
        )
    else:
        cols = st.columns(4)
        cols[0].metric("n válido", fmt_int(result.n_valid))
        cols[1].metric(
            "Potenciais atípicos",
            fmt_int(result.n_flagged),
            help="Valores fora dos limites do método.",
        )
        cols[2].metric("Abaixo do limite", fmt_int(result.n_below))
        cols[3].metric("Acima do limite", fmt_int(result.n_above))
        explain = {
            OutlierMethod.IQR: (
                f"Q1 − {fmt_threshold(result.threshold)}·IQR e "
                f"Q3 + {fmt_threshold(result.threshold)}·IQR, "
                f"com IQR = {fmt_num(result.scale)}"
            ),
            OutlierMethod.ZSCORE: (
                f"média ± {fmt_threshold(result.threshold)} desvios-padrão amostrais "
                f"(média {fmt_num(result.center)}, desvio {fmt_num(result.scale)})"
            ),
            OutlierMethod.ROBUST: (
                f"|0,6745·(x − mediana)/MAD| > {fmt_threshold(result.threshold)} "
                f"(mediana {fmt_num(result.center)}, MAD {fmt_num(result.scale)})"
            ),
        }[method]
        st.caption(
            f"Limites: **{fmt_num(result.lower)}** e **{fmt_num(result.upper)}** — {explain}. "
            f"{fmt_pct(result.share)} dos valores válidos sinalizados."
        )
        if result.note:
            st.info(result.note, icon=":material/info:")

    st.altair_chart(outlier_chart(values, result, column), width="stretch")
    if sample_points(values, result.flagged.index)[1]:
        st.caption(
            "O gráfico mostra uma amostra fixa de 5.000 pontos, com os sinalizados incluídos."
        )

    if result.applicable and result.n_flagged:
        st.markdown("**Registros sinalizados**")
        dataset = get_dataset()
        flagged = result.flagged.sort_values(key=lambda s: s.abs(), ascending=False)
        flagged = flagged.iloc[:MAX_LISTED]
        listing = pd.DataFrame(
            {
                "Registro": [fmt_int(i + 1) for i in flagged.index],
                column: [fmt_num(v) for v in flagged],
                "Posição": ["abaixo" if v < result.lower else "acima" for v in flagged.to_numpy()],
            }
        )
        if not result.scores.empty:
            listing["Pontuação"] = [fmt_num(result.scores.loc[i], 2) for i in flagged.index]
        others = [c for c in dataset.data.columns if c != column][:8]
        context = dataset.data.loc[flagged.index, others].reset_index(drop=True)
        st.dataframe(pd.concat([listing, context], axis=1), hide_index=True, width="stretch")
        caption = (
            "Registro = posição na base importada (1 = primeira linha de dados). Valores "
            "originais das demais colunas, para contexto."
        )
        if result.n_flagged > MAX_LISTED:
            caption += f" Exibidos os {MAX_LISTED} mais extremos."
        st.caption(caption)

    st.markdown("**Comparação dos métodos**")
    st.dataframe(comparison_frame(results), hide_index=True, width="stretch")
    with st.expander("Como cada método funciona"):
        st.markdown(
            "- **IQR (Tukey):** fora de [Q1 − k·IQR ; Q3 + k·IQR]. Não depende da forma da "
            "distribuição; é o mesmo critério do boxplot.\n"
            "- **Z-score:** z = (x − média)/desvio-padrão amostral. Pressupõe distribuição "
            "aproximadamente normal e é sensível aos próprios atípicos, que inflam o desvio. "
            "Com n ≤ 10, nenhum |z| passa de 3, por isso o método não se aplica.\n"
            "- **Z-score robusto:** M = 0,6745·(x − mediana)/MAD. Mediana e MAD quase não "
            "são afetados pelos atípicos; não se aplica quando o MAD é zero.\n\n"
            "Metodologia completa: `docs/metodologia/outliers.md`."
        )
