"""Gráficos e tabelas das páginas de Outliers e Correlações.

Limites, pontuações, coeficientes e contagens vêm prontos do núcleo
(``alexweb_core.stats``); aqui só se formata e se desenha.
"""

import altair as alt
import pandas as pd

from alexweb_core.stats import CorrelationMatrix, CorrelationMethod, OutlierResult
from ui.stats_view import BAR_COLOR, MARK_COLOR, MUTED, NOT_APPLICABLE, fmt_num, style_chart

MAX_POINTS = 5000
"""Pontos desenhados no máximo; acima disso, os demais são amostrados (todos os sinalizados
entram)."""
FLAG_COLOR = "#F5A524"


def sample_points(values: pd.Series, keep: pd.Index) -> tuple[pd.Series, bool]:
    """Até ``MAX_POINTS`` valores, sempre com os de ``keep``; amostra fixa (semente 0)."""
    values = values.dropna()
    if len(values) <= MAX_POINTS:
        return values, False
    keep = keep[: MAX_POINTS // 2]
    rest = values.drop(index=keep).sample(MAX_POINTS - len(keep), random_state=0)
    return pd.concat([values.loc[keep], rest]).sort_index(), True


def outlier_chart(values: pd.Series, result: OutlierResult, title: str) -> alt.Chart:
    """Pontos dispersos na vertical, com os limites do método."""
    points, _ = sample_points(values, result.flagged.index)
    flagged = points.index.isin(result.flagged.index)
    data = pd.DataFrame(
        {
            "valor": points.to_numpy(),
            "registro": points.index + 1,
            "situacao": ["Potencial valor atípico" if f else "Dentro dos limites" for f in flagged],
            # posição vertical determinística, só para separar os pontos
            "y": (points.index.to_numpy() * 0.618034) % 1,
        }
    )
    dots = (
        alt.Chart(data)
        .mark_circle(size=36, opacity=0.75)
        .encode(
            x=alt.X("valor:Q", title=title, scale=alt.Scale(zero=False)),
            y=alt.Y("y:Q", axis=None),
            color=alt.Color(
                "situacao:N",
                title=None,
                scale=alt.Scale(
                    domain=["Dentro dos limites", "Potencial valor atípico"],
                    range=[BAR_COLOR, FLAG_COLOR],
                ),
                legend=alt.Legend(orient="bottom", labelColor=MUTED),
            ),
            tooltip=[
                alt.Tooltip("registro:Q", title="Registro", format=",d"),
                alt.Tooltip("valor:Q", title="Valor"),
                alt.Tooltip("situacao:N", title="Situação"),
            ],
        )
    )
    layers = [dots]
    if result.applicable:
        limits = pd.DataFrame(
            {"limite": [result.lower, result.upper], "nome": ["Limite inferior", "Limite superior"]}
        )
        layers.append(
            alt.Chart(limits)
            .mark_rule(color=MARK_COLOR, strokeDash=[4, 4])
            .encode(
                x="limite:Q",
                tooltip=[alt.Tooltip("nome:N", title=" "), alt.Tooltip("limite:Q", title="Valor")],
            )
        )
    return style_chart(alt.layer(*layers)).properties(height=220)


def comparison_frame(results: list[OutlierResult]) -> pd.DataFrame:
    rows = []
    for r in results:
        rows.append(
            {
                "Método": r.method.label,
                "Limiar": f"{r.threshold:g}".replace(".", ","),
                "Limite inferior": fmt_num(r.lower) if r.applicable else NOT_APPLICABLE,
                "Limite superior": fmt_num(r.upper) if r.applicable else NOT_APPLICABLE,
                "Potenciais atípicos": str(r.n_flagged) if r.applicable else NOT_APPLICABLE,
                "Observação": r.reason or r.note or "",
            }
        )
    return pd.DataFrame(rows)


# --- Correlações ---------------------------------------------------------------------------


def heatmap_chart(m: CorrelationMatrix, method: CorrelationMethod) -> alt.Chart:
    """Mapa de calor com escala divergente de −1 a 1 e o n de cada par no detalhe."""
    values = m.matrix(method)
    order = list(m.columns)
    rows = []
    for a in order:
        for b in order:
            r = values.loc[a, b]
            defined = pd.notna(r)
            rows.append(
                {
                    "x": b,
                    "y": a,
                    "r": float(r) if defined else None,
                    "texto": fmt_num(float(r), 2) if defined else "indef.",
                    "n": int(m.n.loc[a, b]),
                    "claro": defined and abs(r) >= 0.6,
                }
            )
    data = pd.DataFrame(rows)
    base = alt.Chart(data).encode(
        x=alt.X("x:N", sort=order, title=None, axis=alt.Axis(labelAngle=-45)),
        y=alt.Y("y:N", sort=order, title=None),
    )
    tooltip = [
        alt.Tooltip("y:N", title="Variável"),
        alt.Tooltip("x:N", title="Com"),
        alt.Tooltip("texto:N", title=method.label),
        alt.Tooltip("n:Q", title="n do par", format=",d"),
    ]
    cells = base.mark_rect(stroke="#1B1D21", strokeWidth=1).encode(
        color=alt.condition(
            "datum.r === null",
            alt.value("#3A3D44"),
            alt.Color(
                "r:Q",
                title=method.label,
                scale=alt.Scale(scheme="redblue", domain=[-1, 1]),
                legend=alt.Legend(labelColor=MUTED, titleColor=MUTED),
            ),
        ),
        tooltip=tooltip,
    )
    size = 11 if len(order) <= 12 else 8
    labels = base.mark_text(fontSize=size).encode(
        text="texto:N",
        color=alt.condition("datum.claro", alt.value("#FFFFFF"), alt.value("#16181C")),
        tooltip=tooltip,
    )
    # o Streamlit ajusta o gráfico ao espaço ("fit"): a altura inclui os rótulos do eixo x
    height = heatmap_side(len(order)) + 110
    return style_chart(alt.layer(cells, labels)).properties(height=height)


def heatmap_side(n_columns: int) -> int:
    """Lado da área das células, em pixels (células menores quando há muitas colunas)."""
    step = 64 if n_columns <= 8 else 40 if n_columns <= 15 else 26
    return step * n_columns


def scatter_chart(x: pd.Series, y: pd.Series) -> tuple[alt.Chart, bool]:
    """Dispersão das linhas em que as duas colunas têm valor (até ``MAX_POINTS``)."""
    both = pd.DataFrame({"x": x, "y": y}).dropna()
    sampled = len(both) > MAX_POINTS
    if sampled:
        both = both.sample(MAX_POINTS, random_state=0).sort_index()
    data = both.assign(registro=both.index + 1)
    chart = (
        alt.Chart(data)
        .mark_circle(size=40, opacity=0.7, color=BAR_COLOR)
        .encode(
            x=alt.X("x:Q", title=str(x.name), scale=alt.Scale(zero=False)),
            y=alt.Y("y:Q", title=str(y.name), scale=alt.Scale(zero=False)),
            tooltip=[
                alt.Tooltip("registro:Q", title="Registro", format=",d"),
                alt.Tooltip("x:Q", title=str(x.name)),
                alt.Tooltip("y:Q", title=str(y.name)),
            ],
        )
    )
    return style_chart(chart).properties(height=360), sampled


def matrix_frame(values: pd.DataFrame, decimals: int | None = None) -> pd.DataFrame:
    """Matriz formatada no padrão brasileiro, com "—" onde o valor é indefinido."""
    formatted = values.map(lambda v: fmt_num(float(v), decimals) if pd.notna(v) else NOT_APPLICABLE)
    return formatted.rename_axis("Variável").reset_index()
