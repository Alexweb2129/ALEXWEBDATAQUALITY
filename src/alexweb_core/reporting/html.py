"""Relatório de diagnóstico em HTML, autocontido e seguro.

- Um único arquivo, sem scripts, sem fontes ou imagens externas: abre em qualquer
  navegador, inclusive sem internet, e pode ser impresso em PDF pelo navegador.
- Todo texto vindo da base (nomes de colunas, valores, descrições) passa por
  ``html.escape``; uma política de segurança de conteúdo (CSP) bloqueia qualquer recurso
  externo ou script.
- Os números vêm prontos do núcleo; aqui só se formata no padrão brasileiro.
"""

import html
import math
from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

from alexweb_core.quality import QualityReport, display_score
from alexweb_core.schema import DatasetSchema
from alexweb_core.stats import ColumnProfile, OutlierMethod
from alexweb_core.treatment import StepResult
from alexweb_core.validation import RuleResult

NOT_APPLICABLE = "—"


@dataclass(frozen=True)
class ReportData:
    """Tudo o que o relatório exibe (resultados já calculados)."""

    file_name: str
    app_version: str
    schema: DatasetSchema
    quality: QualityReport
    profiles: dict[str, ColumnProfile]
    missing_cells: int
    rule_results: list[RuleResult] = field(default_factory=list)
    outliers: pd.DataFrame | None = None
    outlier_thresholds: dict[OutlierMethod, float] = field(default_factory=dict)
    steps: tuple[StepResult, ...] = ()
    original_rows: int | None = None
    n_imputed: int = 0
    original_score: float | None = None
    generated_at: datetime | None = None


# --- Formatação ----------------------------------------------------------------------------


def _e(value: object) -> str:
    return html.escape(str(value), quote=True)


def fmt_int(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def fmt_num(value: float | None, decimals: int = 2) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return NOT_APPLICABLE
    if float(value).is_integer() and abs(value) < 1e15:
        decimals = 0
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_pct(value: float | None) -> str:
    return NOT_APPLICABLE if value is None else f"{value:.1%}".replace(".", ",")


def fmt_score(value: float | None) -> str:
    """Uma casa decimal; abaixo de 100 nunca aparece como 100 (como no aplicativo)."""
    return NOT_APPLICABLE if value is None else f"{display_score(value):.1f}".replace(".", ",")


def _table(headers: list[str], rows: list[list[object]], numeric: set[int] = frozenset()) -> str:
    if not rows:
        return '<p class="muted">Nada a exibir.</p>'
    head = "".join(f"<th>{_e(h)}</th>" for h in headers)
    body = "".join(
        "<tr>"
        + "".join(
            f'<td class="num">{_e(c)}</td>' if i in numeric else f"<td>{_e(c)}</td>"
            for i, c in enumerate(row)
        )
        + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


# --- Seções --------------------------------------------------------------------------------


def _summary(d: ReportData) -> str:
    q = d.quality
    cards = [
        ("Registros", fmt_int(q.n_rows)),
        ("Colunas", fmt_int(q.n_columns)),
        ("Células ausentes", fmt_int(d.missing_cells)),
        (
            "Data Quality Score",
            fmt_score(q.score.value) if q.score.calculable else "não calculável",
        ),
    ]
    items = "".join(
        f'<div class="card"><div class="label">{_e(k)}</div><div class="value">{_e(v)}</div></div>'
        for k, v in cards
    )
    notes = [
        f"Cobertura do DQS: {q.score.covered} de {q.score.total} dimensões."
        if q.score.calculable
        else f"DQS não calculável: {q.score.reason}."
    ]
    if d.steps:
        notes.append(
            f"Base tratada com {len(d.steps)} "
            f"{'operação' if len(d.steps) == 1 else 'operações'}"
            + (
                f" (de {fmt_int(d.original_rows)} para {fmt_int(q.n_rows)} registros)"
                if d.original_rows is not None
                else ""
            )
            + f"; {fmt_int(d.n_imputed)} células imputadas"
            + (
                f"; DQS da base original: {fmt_score(d.original_score)}"
                if d.original_score is not None
                else ""
            )
            + "."
            + (
                " A imputação eleva a completude, mas não torna o dado mais verdadeiro."
                if d.n_imputed
                else ""
            )
        )
    else:
        notes.append("Base sem tratamento (como foi importada).")
    if not d.schema.confirmed:
        notes.append("O esquema não foi confirmado: os tipos foram sugeridos automaticamente.")
    return (
        f'<section><h2>Resumo</h2><div class="cards">{items}</div>'
        + "".join(f'<p class="muted">{_e(n)}</p>' for n in notes)
        + "</section>"
    )


def _quality(d: ReportData) -> str:
    q = d.quality
    rows = [
        [
            dim.name,
            fmt_score(100 * dim.score) + "%" if dim.evaluable else NOT_APPLICABLE,
            fmt_int(dim.affected),
            fmt_int(dim.evaluated),
            dim.unit,
            fmt_num(q.score.weights.get(key)),
            dim.reason or "",
        ]
        for key, dim in q.dimensions.items()
    ]
    alerts = "".join(
        f'<p class="alert">{_e(a.dimension)} · {_e(a.column + ": " if a.column else "")}{_e(a.description)}</p>'
        for a in q.alerts
    )
    findings = [
        [f.dimension, f.column or "(base inteira)", f.description, fmt_pct(f.share)]
        for f in q.findings
    ]
    return (
        "<section><h2>Qualidade dos dados</h2>"
        + _table(
            ["Dimensão", "Nota", "Afetados", "Avaliados", "Unidade", "Peso", "Observação"],
            rows,
            {1, 2, 3, 5},
        )
        + f'<p class="muted">Nota = 1 − afetados/avaliados. DQS = média ponderada das dimensões '
        f"avaliadas (metodologia v{_e(q.methodology_version)}). Regras do usuário: {q.n_rules}. "
        "Um DQS alto indica conformidade com os critérios avaliados, não que os dados sejam "
        "verdadeiros.</p>"
        + alerts
        + "<h3>Problemas encontrados</h3>"
        + _table(["Dimensão", "Coluna", "Problema", "% dos registros"], findings, {3})
        + "</section>"
    )


def _schema(d: ReportData) -> str:
    rows = []
    for column in d.schema:
        p = d.profiles.get(column.name)
        rows.append(
            [
                column.name,
                column.kind,
                column.stat_kind,
                fmt_int(p.n_valid if p else column.n_conforming),
                fmt_int(p.n_missing if p else 0),
                fmt_int(p.n_nonconforming if p else column.n_nonconforming),
            ]
        )
    return (
        "<section><h2>Esquema</h2>"
        + _table(
            ["Coluna", "Tipo", "Natureza", "Válidos", "Ausentes", "Não conformes"], rows, {3, 4, 5}
        )
        + "</section>"
    )


def _statistics(d: ReportData) -> str:
    rows = []
    for p in d.profiles.values():
        s = p.numeric
        if s is None or s.n_valid == 0:
            continue
        rows.append(
            [p.name, fmt_int(s.n_valid)]
            + [
                fmt_num(m.value)
                for m in (s.mean, s.median, s.std, s.minimum, s.q1, s.q3, s.maximum)
            ]
        )
    return (
        "<section><h2>Estatística descritiva</h2>"
        + _table(
            [
                "Variável",
                "n válido",
                "Média",
                "Mediana",
                "Desvio-padrão",
                "Mínimo",
                "Q1",
                "Q3",
                "Máximo",
            ],
            rows,
            set(range(1, 9)),
        )
        + '<p class="muted">Ausentes e não conformes excluídos; desvio-padrão amostral (n − 1); '
        "quartis por interpolação linear (tipo 7, como QUARTIL.INC do Excel).</p></section>"
    )


def _rules(d: ReportData) -> str:
    if not d.rule_results:
        return '<section><h2>Regras de validação</h2><p class="muted">Nenhuma regra definida.</p></section>'
    rows = []
    for r in d.rule_results:
        if r.error:
            status = f"não aplicada: {r.error}"
        else:
            status = "atendida" if r.passed else "não atendida"
        rows.append(
            [
                r.rule.column,
                r.rule.label,
                str(r.rule.severity),
                fmt_int(r.checked),
                fmt_int(r.count) if not r.error else NOT_APPLICABLE,
                status,
            ]
        )
    return (
        "<section><h2>Regras de validação</h2>"
        + _table(
            ["Coluna", "Regra", "Severidade", "Verificados", "Ocorrências", "Situação"],
            rows,
            {3, 4},
        )
        + '<p class="muted">CPF, CNPJ e CEP são verificados estruturalmente: válido não significa existente.</p></section>'
    )


def _outliers(d: ReportData) -> str:
    if d.outliers is None or d.outliers.empty:
        return ""
    methods = list(OutlierMethod)
    headers = ["Variável", "n válido"] + [
        f"{m.label} ({d.outlier_thresholds.get(m, m.default_threshold):g})".replace(".", ",")
        for m in methods
    ]
    rows = [
        [r["coluna"], fmt_int(int(r["n_valido"]))]
        + [NOT_APPLICABLE if pd.isna(r[m.value]) else fmt_int(int(r[m.value])) for m in methods]
        for _, r in d.outliers.iterrows()
    ]
    return (
        "<section><h2>Potenciais valores atípicos</h2>"
        + _table(headers, rows, set(range(1, 2 + len(methods))))
        + '<p class="muted">Os métodos apenas sinalizam valores; nada foi removido. “—”: método '
        "não aplicável (z-score com n ≤ 10 ou desvio zero; MAD igual a zero).</p></section>"
    )


def _treatment(d: ReportData) -> str:
    if not d.steps:
        return ""
    rows = [
        [
            i,
            s.operation.describe(),
            fmt_int(s.rows_removed),
            fmt_int(s.cells_changed),
            fmt_int(s.cells_imputed),
        ]
        for i, s in enumerate(d.steps, start=1)
    ]
    return (
        "<section><h2>Tratamento aplicado</h2>"
        + _table(
            ["Nº", "Operação", "Registros removidos", "Células alteradas", "Células imputadas"],
            rows,
            {0, 2, 3, 4},
        )
        + '<p class="muted">Operações confirmadas pelo usuário, aplicadas em ordem sobre a base '
        "original, que não foi alterada.</p></section>"
    )


_STYLE = """
body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:#1d1f23;
max-width:1080px;margin:32px auto;padding:0 24px;line-height:1.45}
h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:32px 0 10px;
border-bottom:2px solid #FFC727;padding-bottom:4px}h3{font-size:15px;margin:18px 0 8px}
.muted{color:#5b616b;font-size:13px}.eyebrow{color:#9a7300;font-size:12px;
letter-spacing:.12em;text-transform:uppercase;font-weight:600}
table{border-collapse:collapse;width:100%;font-size:13px;margin:6px 0}
th,td{border:1px solid #dde0e5;padding:5px 8px;text-align:left;vertical-align:top}
th{background:#f4f5f7}td.num{text-align:right;font-variant-numeric:tabular-nums}
.cards{display:flex;gap:12px;flex-wrap:wrap}.card{border:1px solid #dde0e5;
border-radius:8px;padding:10px 14px;min-width:150px}.card .label{font-size:12px;color:#5b616b}
.card .value{font-size:22px;font-weight:600}.alert{background:#fff4d6;
border-left:4px solid #e0a000;padding:6px 10px;font-size:13px}
footer{margin:40px 0 20px;font-size:12px;color:#5b616b}
@media print{body{margin:0}h2{break-after:avoid}table{break-inside:auto}}
"""


def build_report(d: ReportData) -> str:
    """HTML completo do relatório de diagnóstico."""
    when = (d.generated_at or datetime.now()).strftime("%d/%m/%Y %H:%M")
    sections = [
        _summary(d),
        _quality(d),
        _schema(d),
        _statistics(d),
        _rules(d),
        _outliers(d),
        _treatment(d),
    ]
    return (
        '<!DOCTYPE html>\n<html lang="pt-BR"><head><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'\">"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>Relatório de diagnóstico — {_e(d.file_name)}</title><style>{_STYLE}</style></head>"
        "<body><header>"
        '<div class="eyebrow">AlexWeb Data Quality · relatório de diagnóstico</div>'
        f"<h1>{_e(d.file_name)}</h1>"
        f'<p class="muted">Gerado em {_e(when)} · versão {_e(d.app_version)} do aplicativo</p>'
        "</header>"
        + "".join(sections)
        + "<footer>Cálculos determinísticos, documentados em docs/metodologia/ no repositório "
        "do projeto. O relatório descreve a conformidade dos dados com os critérios avaliados; "
        "não atesta que os dados sejam verdadeiros. Correlação não implica causalidade."
        "</footer></body></html>"
    )
