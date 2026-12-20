"""Exibição da avaliação de qualidade: DQS, dimensões, achados e gráficos.

Notas, contagens e achados vêm prontos do núcleo (``alexweb_core.quality``).
"""

import altair as alt
import pandas as pd
import streamlit as st

from alexweb_core.quality import DimensionScore, Finding, QualityReport, display_score
from ui.dataset_view import fmt_int
from ui.state import get_treatment
from ui.stats_view import BAR_COLOR, CHART_HEIGHT, NOT_APPLICABLE, fmt_num, fmt_pct, style_chart

METHODOLOGY_URL = (
    "https://github.com/Alexweb2129/ALEXWEBDATAQUALITY/blob/main/docs/metodologia/dqs.md"
)


def fmt_score(value: float | None) -> str:
    """Nota de 0 a 100 com uma casa decimal."""
    return NOT_APPLICABLE if value is None else fmt_num(display_score(value), 1)


def _dimension_metric(container, d: DimensionScore) -> None:
    if d.evaluable:
        container.metric(
            d.name,
            f"{fmt_score(100 * d.score)}%",
            help=f"{fmt_int(d.affected)} de {fmt_int(d.evaluated)} {d.unit} com problema.",
        )
        container.caption(f"{fmt_int(d.affected)} de {fmt_int(d.evaluated)} {d.unit}")
    else:
        container.metric(d.name, NOT_APPLICABLE, help="Dimensão não avaliável.")
        container.caption(f"Não avaliável: {d.reason}.")


def dqs_panel(report: QualityReport) -> None:
    """DQS, cobertura e as quatro dimensões."""
    score = report.score
    with st.container(border=True):
        left, *dims = st.columns([1.3, 1, 1, 1, 1])
        with left:
            st.metric(
                "Data Quality Score",
                fmt_score(score.value) if score.calculable else "não calculável",
                help="Média ponderada das dimensões avaliadas, de 0 a 100. Um DQS de 100 "
                "indica conformidade com os critérios avaliados, não que os dados sejam "
                "verdadeiros.",
            )
            if score.calculable:
                st.caption(f"Cobertura: {score.covered} de {score.total} dimensões")
            else:
                st.caption(f"Não calculável: {score.reason}.")
        for container, d in zip(dims, report.dimensions.values(), strict=True):
            _dimension_metric(container, d)
        weights = score.weights
        custom = len(set(weights.values())) > 1
        st.caption(
            f"{fmt_int(report.n_rows)} registros · {fmt_int(report.n_columns)} colunas · "
            f"regras do usuário: {report.n_rules} (o tipo de cada coluna é verificado sempre)"
            f" · pesos {'personalizados' if custom else 'iguais'} · "
            f"metodologia v{report.methodology_version}"
        )
        treatment = get_treatment()
        if treatment is not None:
            st.caption(
                f":material/cleaning_services: Base tratada ({len(treatment.steps)} "
                f"{'operação' if len(treatment.steps) == 1 else 'operações'}): "
                f"{fmt_int(treatment.n_imputed)} células imputadas "
                f"({fmt_pct(treatment.imputed_share)}). A imputação eleva a completude, mas "
                "não torna o dado mais verdadeiro."
            )
    for alert in report.alerts:
        where = f"**{alert.column}**: " if alert.column else ""
        st.warning(f"{alert.dimension} · {where}{alert.description}", icon=":material/warning:")


def findings_frame(findings: list[Finding]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Dimensão": [f.dimension for f in findings],
            "Coluna": [f.column or "(base inteira)" for f in findings],
            "Problema": [f.description for f in findings],
            "% dos registros": [fmt_pct(f.share) for f in findings],
        }
    )


def findings_table(findings: list[Finding], limit: int | None = None) -> None:
    if not findings:
        st.success(
            "Nenhum problema encontrado nos critérios avaliados.", icon=":material/check_circle:"
        )
        return
    shown = findings[:limit] if limit else findings
    st.dataframe(findings_frame(shown), hide_index=True, width="stretch")
    if limit and len(findings) > limit:
        st.caption(f"Exibindo {limit} de {len(findings)} problemas.")


def missing_chart(by_column: pd.DataFrame) -> alt.Chart:
    data = by_column.assign(rotulo=by_column["percentual"].map(fmt_pct))
    chart = (
        alt.Chart(data)
        .mark_bar(color=BAR_COLOR)
        .encode(
            y=alt.Y("coluna:N", sort="-x", title=None),
            x=alt.X(
                "percentual:Q",
                title="Valores ausentes",
                axis=alt.Axis(format="%"),
                scale=alt.Scale(domain=[0, 1]),
            ),
            tooltip=[
                alt.Tooltip("coluna:N", title="Coluna"),
                alt.Tooltip("ausentes:Q", title="Ausentes", format=",d"),
                alt.Tooltip("rotulo:N", title="Percentual"),
            ],
        )
    )
    return style_chart(chart).properties(height=max(CHART_HEIGHT // 2, 30 * len(data)))
