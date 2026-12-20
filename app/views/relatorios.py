"""Relatórios: exportação da base, relatório de diagnóstico em HTML e histórico em JSON."""

from datetime import date, datetime
from pathlib import Path

import streamlit as st

from alexweb_core import __version__
from alexweb_core.export import ExportFormat, export_dataset
from alexweb_core.reporting import ReportData, build_report
from alexweb_core.schema import convert
from alexweb_core.stats import outlier_overview
from alexweb_core.treatment import operations_to_json
from ui.dataset_view import fmt_int
from ui.layout import page_header
from ui.registry import page_by_key
from ui.state import (
    cached_export,
    get_base_schema,
    get_dataset,
    get_operations,
    get_original_dataset,
    get_original_quality,
    get_outlier_thresholds,
    get_profiles,
    get_quality,
    get_quality_config,
    get_rule_results,
    get_rules,
    get_schema,
    get_treatment,
    get_typed,
    has_export,
    is_schema_confirmed,
    quantitative_columns,
)
from ui.stats_view import schema_notice


def plural(count: int, singular: str, plural_form: str) -> str:
    return f"{fmt_int(count)} {singular if count == 1 else plural_form}"


page = page_by_key("relatorios")
page_header(page)

original = get_original_dataset()
if original is None:
    st.info("Nenhuma base carregada. Importe um arquivo para começar.", icon=":material/upload:")
    st.page_link("views/importacao.py", label="Ir para a Importação", icon=":material/upload_file:")
    st.stop()

schema_notice(is_schema_confirmed())
treatment = get_treatment()
stem = Path(original.file_name).stem or "base"
st.caption(
    "Os arquivos são gerados na memória da sua sessão e baixados diretamente pelo "
    "navegador: nada é gravado no servidor."
)

# --- Exportação ---------------------------------------------------------------------------

st.subheader("Exportar a base")
left, right = st.columns(2)
which = left.radio(
    "Base",
    ["tratada", "original"] if treatment else ["original"],
    format_func=lambda v: (
        "Base tratada (ativa nas análises)" if v == "tratada" else "Base original"
    ),
    key="export_which",
)
fmt = right.radio("Formato", list(ExportFormat), format_func=lambda f: f.label, key="export_format")
protect = True
if fmt is not ExportFormat.XLSX:
    protect = st.checkbox(
        "Proteger contra injeção de fórmulas",
        value=True,
        key="export_protect",
        help="Textos que começam com =, +, -, @, tabulação ou retorno de carro recebem um "
        "apóstrofo no início, para que o Excel ou outra planilha não os executem como "
        "fórmula. Números negativos não são alterados.",
    )
    if not protect:
        st.warning(
            "Sem a proteção, abrir o arquivo numa planilha pode executar fórmulas escritas "
            "nos dados. Use só se o arquivo for lido por outro programa.",
            icon=":material/gpp_maybe:",
        )

if which == "tratada":
    data, typed, schema = get_dataset().data, get_typed(), get_schema()
    file_stem = f"{stem}_tratada"
else:
    base = get_base_schema()
    data, schema = original.data, base
    typed = None
    file_stem = stem


def _export():
    converted = typed if typed is not None else convert(data, schema)
    return export_dataset(data, converted, schema, fmt, protect, file_stem)


export_key = ("export", which, fmt.value, protect)
if fmt is ExportFormat.XLSX and not has_export(export_key):
    st.caption(
        "O arquivo Excel é gerado sob demanda: em bases grandes, pode levar alguns segundos."
    )
    if not st.button("Gerar o arquivo Excel", icon=":material/table:", key="build_xlsx"):
        result = None
    else:
        with st.spinner("Gerando o arquivo Excel..."):
            result = cached_export(export_key, _export)
else:
    with st.spinner("Gerando o arquivo..."):
        result = cached_export(export_key, _export)

if result is not None:
    st.download_button(
        f"Baixar {result.file_name}",
        data=result.content,
        file_name=result.file_name,
        mime=result.mime,
        type="primary",
        icon=":material/download:",
        key="download_export",
    )
    facts = [f"{fmt_int(result.n_rows)} registros", f"{fmt_int(result.n_columns)} colunas"]
    if fmt is ExportFormat.XLSX:
        if result.formula_like:
            facts.append(
                f"{fmt_int(result.formula_like)} textos que começam como fórmula, gravados como "
                "texto (não são executados)"
            )
    elif protect and result.neutralized:
        facts.append(
            plural(result.neutralized, "texto neutralizado", "textos neutralizados")
            + " com apóstrofo"
        )
    if result.kept_as_text:
        facts.append(
            plural(
                result.kept_as_text,
                "valor não conforme exportado como estava",
                "valores não conformes exportados como estavam",
            )
        )
    st.caption(" · ".join(facts) + ".")
    st.caption(
        {
            ExportFormat.CSV_BR: "Separador ; · vírgula decimal · datas dd/mm/aaaa · UTF-8 com BOM "
            "(acentos corretos no Excel).",
            ExportFormat.CSV_INTL: "Separador , · ponto decimal · datas aaaa-mm-dd · UTF-8.",
            ExportFormat.XLSX: "Números e datas como valores do Excel; textos sempre como texto.",
        }[fmt]
        + " Números sem separador de milhar; símbolos como R$ e % não são gravados. Reimportar "
        "o arquivo reproduz os dados."
    )

# --- Relatório ------------------------------------------------------------------------------

st.subheader("Relatório de diagnóstico")
st.caption(
    "Arquivo HTML único, sem scripts nem recursos externos: abre em qualquer navegador e "
    "pode ser salvo em PDF pela impressão. Traz o resumo da base, o DQS e as dimensões, os "
    "problemas encontrados, o esquema, a estatística descritiva, as regras, os potenciais "
    "valores atípicos e o tratamento aplicado. Descreve a base ativa."
)


def _report() -> bytes:
    numeric = quantitative_columns()
    thresholds = get_outlier_thresholds()
    original_quality = get_original_quality() if treatment else None
    data_ = ReportData(
        file_name=original.file_name,
        app_version=__version__,
        schema=get_schema(),
        quality=get_quality(),
        profiles=get_profiles(),
        missing_cells=int(get_dataset().data.isna().to_numpy().sum()),
        rule_results=get_rule_results(),
        outliers=outlier_overview(get_typed().data[numeric], thresholds) if numeric else None,
        outlier_thresholds=thresholds,
        steps=treatment.steps if treatment else (),
        original_rows=len(original.data) if treatment else None,
        n_imputed=treatment.n_imputed if treatment else 0,
        original_score=original_quality.score.value if original_quality else None,
        generated_at=datetime.now(),
    )
    return build_report(data_).encode("utf-8")


with st.spinner("Gerando o relatório..."):
    report_key = (
        "report",
        repr(get_outlier_thresholds()),
        repr(get_rules()),
        repr(get_quality_config()),
        date.today(),
    )
    report = cached_export(report_key, _report)
st.download_button(
    f"Baixar relatorio_{stem}.html",
    data=report,
    file_name=f"relatorio_{stem}.html",
    mime="text/html",
    icon=":material/description:",
    key="download_report",
)

# --- Histórico ------------------------------------------------------------------------------

st.subheader("Histórico do tratamento")
if not get_operations():
    st.caption("Nenhuma operação aplicada: não há histórico a exportar.")
else:
    history = operations_to_json(treatment.steps, original.file_name, __version__)
    st.download_button(
        f"Baixar tratamento_{stem}.json",
        data=history.encode("utf-8"),
        file_name=f"tratamento_{stem}.json",
        mime="application/json",
        icon=":material/history:",
        key="download_history",
    )
    st.caption(
        plural(len(treatment.steps), "operação", "operações")
        + ", com parâmetros e efeito de cada uma. O arquivo "
        "pode ser carregado na página Tratamento de Dados para reaplicar as mesmas "
        "operações em outra base com as mesmas colunas."
    )
