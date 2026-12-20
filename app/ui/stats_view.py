"""Exibição dos resultados estatísticos: tabelas formatadas e gráficos Altair.

Os números, intervalos, cercas e contagens vêm prontos do núcleo (``alexweb_core.stats``).
Aqui só se formata em português e se desenha.
"""

import math

import altair as alt
import pandas as pd
import streamlit as st

from alexweb_core.schema import StatKind
from alexweb_core.stats import (
    INTEGER_BARS_RULE,
    PERCENTILES,
    BoxplotStats,
    ColumnProfile,
    FrequencyTable,
    Histogram,
    Measure,
    NumericSummary,
    TimeCounts,
)
from ui.dataset_view import fmt_int

NOT_APPLICABLE = "—"
BAR_COLOR = "#4C8DF6"  # azul complementar da identidade visual
MARK_COLOR = "#F2F2F2"  # mediana e potenciais valores atípicos
MUTED = "#9CA0A8"
GRID = "#2A2C31"
CHART_HEIGHT = 260

# Eixos e dicas dos gráficos no padrão brasileiro: vírgula decimal, ponto de milhar.
PT_BR_LOCALE = {
    "number": {"decimal": ",", "thousands": ".", "grouping": [3], "currency": ["R$ ", ""]},
    "time": {
        "dateTime": "%A, %e de %B de %Y. %X",
        "date": "%d/%m/%Y",
        "time": "%H:%M:%S",
        "periods": ["AM", "PM"],
        "days": ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"],
        "shortDays": ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"],
        "months": [
            "Janeiro",
            "Fevereiro",
            "Março",
            "Abril",
            "Maio",
            "Junho",
            "Julho",
            "Agosto",
            "Setembro",
            "Outubro",
            "Novembro",
            "Dezembro",
        ],
        "shortMonths": [
            "Jan",
            "Fev",
            "Mar",
            "Abr",
            "Mai",
            "Jun",
            "Jul",
            "Ago",
            "Set",
            "Out",
            "Nov",
            "Dez",
        ],
    },
}


# --- Formatação ----------------------------------------------------------------------------


def fmt_num(value: float | None, decimals: int | None = None) -> str:
    """Número no padrão brasileiro (1.234,56). Casas decimais adaptadas à grandeza."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return NOT_APPLICABLE
    if decimals is None:
        size = abs(value)
        if float(value).is_integer() and size < 1e15:
            decimals = 0
        elif size >= 1:
            decimals = 2
        else:
            decimals = 4
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_pct(value: float) -> str:
    return f"{value:.1%}".replace(".", ",")


def fmt_measure(measure: Measure, decimals: int | None = None) -> str:
    return fmt_num(measure.value, decimals) if measure.applicable else NOT_APPLICABLE


def _reasons(rows: dict[str, Measure]) -> list[str]:
    return [f"**{name}**: {m.reason}" for name, m in rows.items() if not m.applicable and m.reason]


# --- Tabelas -------------------------------------------------------------------------------


def numeric_overview(profiles: list[ColumnProfile]) -> pd.DataFrame:
    """Uma linha por variável quantitativa, com as medidas principais."""
    rows = []
    for p in profiles:
        s = p.numeric
        rows.append(
            {
                "Variável": p.name,
                "n válido": fmt_int(s.n_valid),
                "Ausentes": fmt_int(s.n_missing),
                "Não conformes": fmt_int(s.n_nonconforming),
                "Média": fmt_measure(s.mean),
                "Mediana": fmt_measure(s.median),
                "Desvio-padrão": fmt_measure(s.std),
                "Mínimo": fmt_measure(s.minimum),
                "Q1": fmt_measure(s.q1),
                "Q3": fmt_measure(s.q3),
                "Máximo": fmt_measure(s.maximum),
                "CV": fmt_pct(s.cv.value) if s.cv.applicable else NOT_APPLICABLE,
                "Assimetria": fmt_measure(s.skewness, 3),
                "Curtose": fmt_measure(s.kurtosis, 3),
            }
        )
    return pd.DataFrame(rows)


def _modes_text(s: NumericSummary) -> str:
    if not s.modes:
        return s.mode_note or NOT_APPLICABLE
    text = "; ".join(fmt_num(m) for m in s.modes) + f" ({fmt_int(s.mode_count)} vezes cada)"
    return f"{text}. {s.mode_note}" if s.mode_note else text


def numeric_details(s: NumericSummary) -> None:
    """Todas as medidas de uma variável quantitativa, com os motivos de "não aplicável"."""
    position = {
        "Média": s.mean,
        "Mediana": s.median,
        "Mínimo": s.minimum,
        "Máximo": s.maximum,
        "Amplitude": s.range,
    }
    spread = {
        "Variância amostral (n − 1)": s.variance,
        "Desvio-padrão amostral": s.std,
        "Variância populacional (n)": s.variance_population,
        "Desvio-padrão populacional": s.std_population,
        "Intervalo interquartil (IQR)": s.iqr,
    }
    shape = {
        "Assimetria (G1)": s.skewness,
        "Curtose de excesso (G2)": s.kurtosis,
    }
    left, middle, right = st.columns(3)
    with left:
        st.markdown("**Posição**")
        st.dataframe(_measure_frame(position), hide_index=True, width="stretch")
        st.markdown(f"**Moda:** {_modes_text(s)}")
    with middle:
        st.markdown("**Dispersão**")
        cv = fmt_pct(s.cv.value) if s.cv.applicable else NOT_APPLICABLE
        frame = _measure_frame(spread)
        frame.loc[len(frame)] = ["Coeficiente de variação", cv]
        st.dataframe(frame, hide_index=True, width="stretch")
    with right:
        st.markdown("**Forma**")
        st.dataframe(_measure_frame(shape, 3), hide_index=True, width="stretch")
        st.markdown("**Percentis**")
        st.dataframe(
            pd.DataFrame(
                {
                    "Percentil": [f"P{p}" for p in PERCENTILES],
                    "Valor": [fmt_measure(s.percentiles[p]) for p in PERCENTILES],
                }
            ),
            hide_index=True,
            width="stretch",
        )
    reasons = _reasons({**position, **spread, **shape, "Coeficiente de variação": s.cv})
    if reasons:
        st.caption("Não aplicável — " + " · ".join(reasons))


def _measure_frame(rows: dict[str, Measure], decimals: int | None = None) -> pd.DataFrame:
    return pd.DataFrame(
        {"Medida": list(rows), "Valor": [fmt_measure(m, decimals) for m in rows.values()]}
    )


def frequency_frame(table: FrequencyTable, cumulative: bool) -> pd.DataFrame:
    frame = pd.DataFrame(
        {
            "Categoria": table.table["categoria"],
            "Frequência": table.table["frequencia"].map(fmt_int),
            "%": table.table["percentual"].map(fmt_pct),
        }
    )
    if cumulative:
        frame["% acumulado"] = table.table["percentual_acumulado"].map(fmt_pct)
    return frame


# --- Gráficos ------------------------------------------------------------------------------


def style_chart(chart: alt.Chart) -> alt.Chart:
    return (
        chart.properties(height=CHART_HEIGHT)
        .configure(background="transparent", locale=PT_BR_LOCALE)
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=MUTED, titleColor=MUTED, gridColor=GRID, domainColor=GRID, tickColor=GRID
        )
    )


def histogram_chart(h: Histogram, title: str) -> alt.Chart:
    if h.rule == INTEGER_BARS_RULE:
        labels = [fmt_num(a + 0.5) for a in h.bins["inicio"]]
    else:
        pairs = zip(h.bins["inicio"], h.bins["fim"], strict=True)
        labels = [f"{fmt_num(a)} a {fmt_num(b)}" for a, b in pairs]
    data = h.bins.assign(faixa=labels)
    chart = (
        alt.Chart(data)
        .mark_bar(color=BAR_COLOR)
        .encode(
            x=alt.X("inicio:Q", bin="binned", title=title),
            x2="fim:Q",
            y=alt.Y("frequencia:Q", title="Frequência"),
            tooltip=[
                alt.Tooltip("faixa:N", title="Intervalo"),
                alt.Tooltip("frequencia:Q", title="Frequência", format=",d"),
            ],
        )
    )
    return style_chart(chart)


def boxplot_chart(b: BoxplotStats, title: str) -> alt.Chart:
    """Boxplot horizontal desenhado a partir das estatísticas do núcleo."""
    box = pd.DataFrame(
        [
            {
                "q1": b.q1,
                "mediana": b.median,
                "q3": b.q3,
                "min": b.whisker_low,
                "max": b.whisker_high,
                "y": "",
            }
        ]
    )
    tooltip = [
        alt.Tooltip("min:Q", title="Bigode inferior"),
        alt.Tooltip("q1:Q", title="Q1"),
        alt.Tooltip("mediana:Q", title="Mediana"),
        alt.Tooltip("q3:Q", title="Q3"),
        alt.Tooltip("max:Q", title="Bigode superior"),
    ]
    base = alt.Chart(box).encode(y=alt.Y("y:N", title=None, axis=None))
    whisker = base.mark_rule(color=MUTED, strokeWidth=2).encode(
        x=alt.X("min:Q", title=title, scale=alt.Scale(zero=False)), x2="max:Q"
    )
    body = base.mark_bar(color=BAR_COLOR, size=40, opacity=0.85).encode(
        x="q1:Q", x2="q3:Q", tooltip=tooltip
    )
    median = base.mark_tick(color=MARK_COLOR, size=40, thickness=2).encode(
        x="mediana:Q", tooltip=tooltip
    )
    layers = [whisker, body, median]
    if b.outliers:
        points = pd.DataFrame({"valor": b.outliers, "y": ""})
        layers.append(
            alt.Chart(points)
            .mark_point(color=MARK_COLOR, size=60, filled=False, strokeWidth=1.5)
            .encode(
                x="valor:Q",
                y=alt.Y("y:N", axis=None),
                tooltip=[alt.Tooltip("valor:Q", title="Potencial valor atípico")],
            )
        )
    return style_chart(alt.layer(*layers)).properties(height=140)


def bar_chart(table: FrequencyTable, ordered: bool) -> alt.Chart:
    data = table.table.assign(pct=table.table["percentual"])
    sort = list(data["categoria"]) if ordered else "-x"
    chart = (
        alt.Chart(data)
        .mark_bar(color=BAR_COLOR)
        .encode(
            y=alt.Y("categoria:N", sort=sort, title=None),
            x=alt.X("frequencia:Q", title="Frequência"),
            tooltip=[
                alt.Tooltip("categoria:N", title="Categoria"),
                alt.Tooltip("frequencia:Q", title="Frequência", format=",d"),
                alt.Tooltip("pct:Q", title="Percentual", format=".1%"),
            ],
        )
    )
    height = max(CHART_HEIGHT // 2, 34 * len(data))
    return style_chart(chart).properties(height=height)


def time_chart(t: TimeCounts) -> alt.Chart:
    chart = (
        alt.Chart(t.counts)
        .mark_bar(color=BAR_COLOR)
        .encode(
            x=alt.X("periodo:N", sort=None, title=t.granularity.capitalize()),
            y=alt.Y("frequencia:Q", title="Registros"),
            tooltip=[
                alt.Tooltip("periodo:N", title="Período"),
                alt.Tooltip("frequencia:Q", title="Registros", format=",d"),
            ],
        )
    )
    return style_chart(chart)


# --- Blocos de tela ------------------------------------------------------------------------


def counts_row(p: ColumnProfile) -> None:
    st.caption(f"**{p.name}** · {p.stat_kind}")
    cols = st.columns(3)
    cols[0].metric("n válido", fmt_int(p.n_valid), help="Valores usados nos cálculos.")
    cols[1].metric("Ausentes", fmt_int(p.n_missing), help="Células vazias na origem.")
    cols[2].metric(
        "Não conformes",
        fmt_int(p.n_nonconforming),
        help="Valores preenchidos, mas não conformes com o tipo da coluna; ficam fora "
        "dos cálculos.",
    )


def quantitative_view(p: ColumnProfile) -> None:
    left, right = st.columns([3, 2])
    with left:
        st.markdown("**Histograma**")
        st.altair_chart(histogram_chart(p.histogram, p.name), width="stretch")
        st.caption(f"Intervalos: {p.histogram.rule}.")
    with right:
        b = p.boxplot
        st.markdown("**Boxplot**")
        st.altair_chart(boxplot_chart(b, p.name), width="stretch")
        st.caption(
            f"Cercas de Tukey (1,5 × IQR): {fmt_num(b.lower_fence)} e {fmt_num(b.upper_fence)}. "
            f"Potenciais valores atípicos: {fmt_int(b.n_below)} abaixo e "
            f"{fmt_int(b.n_above)} acima. Nada é removido."
        )
        if b.note:
            st.caption(b.note)
        if b.n_below + b.n_above > len(b.outliers):
            st.caption(f"O gráfico mostra os {fmt_int(len(b.outliers))} menores desses valores.")
    numeric_details(p.numeric)


def qualitative_view(p: ColumnProfile) -> None:
    f = p.frequencies
    ordered = p.stat_kind is StatKind.ORDINAL and f.median_category is not None
    left, right = st.columns([2, 3])
    with left:
        st.dataframe(frequency_frame(f, cumulative=ordered), hide_index=True, width="stretch")
    with right:
        st.altair_chart(bar_chart(f, ordered), width="stretch")
    facts = [f"{fmt_int(f.n_categories)} categorias distintas"]
    if f.modes:
        facts.append("moda: " + ", ".join(f.modes))
    if f.median_category:
        facts.append(f"categoria mediana: {f.median_category}")
    if f.grouped:
        facts.append(f"{fmt_int(f.grouped)} categorias menos frequentes reunidas em “Outras”")
    if f.out_of_order:
        facts.append("fora da ordem informada: " + ", ".join(f.out_of_order))
    st.caption(" · ".join(facts) + ". Percentuais sobre os valores válidos.")


def temporal_view(p: ColumnProfile) -> None:
    t = p.time
    st.caption(
        f"De {t.first:%d/%m/%Y} a {t.last:%d/%m/%Y} ({fmt_int(t.span_days)} dias) · "
        f"registros por {t.granularity}, incluídos os períodos sem registros."
    )
    st.altair_chart(time_chart(t), width="stretch")


def text_view(p: ColumnProfile) -> None:
    t = p.text
    cols = st.columns(4)
    cols[0].metric("Valores distintos", fmt_int(t.n_distinct))
    cols[1].metric(
        "Valores repetidos",
        fmt_int(t.n_repeated_values),
        help="Valores distintos que aparecem mais de uma vez.",
    )
    if t.mean_length is not None:
        cols[2].metric("Comprimento médio", fmt_num(t.mean_length, 1))
        cols[3].metric("Mín. – máx.", f"{t.min_length} – {t.max_length}")


def column_view(p: ColumnProfile) -> None:
    """Perfil completo de uma coluna, conforme a sua natureza estatística."""
    counts_row(p)
    if p.note:
        st.info(p.note, icon=":material/info:")
    if p.n_valid == 0:
        return
    if p.numeric is not None:
        quantitative_view(p)
    elif p.frequencies is not None:
        qualitative_view(p)
    elif p.time is not None:
        temporal_view(p)
    elif p.text is not None:
        text_view(p)


def schema_notice(confirmed: bool) -> None:
    if not confirmed:
        st.warning(
            "O esquema ainda não foi confirmado: as análises usam os tipos sugeridos "
            "automaticamente. Revise-os no Data Explorer.",
            icon=":material/rule:",
        )
