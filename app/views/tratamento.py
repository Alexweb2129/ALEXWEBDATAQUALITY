"""Tratamento de Dados: operações confirmadas, histórico, desfazer e antes/depois."""

import pandas as pd
import streamlit as st

from alexweb_core.schema import QUANTITATIVE, DataKind, convert
from alexweb_core.treatment import (
    MAX_OPERATIONS,
    CaseMode,
    ChangeCase,
    HistoryError,
    ImputationMethod,
    MarkNonconformingMissing,
    RemoveDuplicates,
    RemoveRows,
    ReplaceValue,
    RowCondition,
    StandardizeDates,
    TrimSpaces,
    UnifyVariants,
    apply_operation,
    apply_operations,
    compare_numeric,
    compare_overview,
    compare_quality,
    operations_from_json,
    propose_imputation,
)
from ui.dataset_view import fmt_int
from ui.layout import page_header
from ui.quality_view import fmt_score
from ui.registry import page_by_key
from ui.state import (
    get_base_schema,
    get_dataset,
    get_operations,
    get_original_dataset,
    get_original_quality,
    get_quality,
    get_quality_config,
    get_treatment,
    get_typed,
    is_schema_confirmed,
    set_operations,
)
from ui.stats_view import NOT_APPLICABLE, fmt_num, fmt_pct, schema_notice

MAX_DISTINCT_CHOICES = 100
MAX_HISTORY_BYTES = 200 * 1024

OPERATIONS = {
    "duplicados": "Remover registros duplicados",
    "remover": "Remover registros por condição",
    "imputar": "Imputar valores ausentes",
    "nao_conformes": "Marcar não conformes como ausentes",
    "espacos": "Remover espaços extras",
    "variantes": "Unificar variantes (caixa, acento, espaços)",
    "caixa": "Padronizar caixa (maiúsculas/minúsculas)",
    "substituir": "Substituir um valor",
    "datas": "Padronizar formato de datas",
}

page = page_by_key("tratamento")
page_header(page)

original = get_original_dataset()
if original is None:
    st.info("Nenhuma base carregada. Importe um arquivo para começar.", icon=":material/upload:")
    st.page_link("views/importacao.py", label="Ir para a Importação", icon=":material/upload_file:")
    st.stop()

schema_notice(is_schema_confirmed())
base = get_base_schema()
operations = get_operations()
treatment = get_treatment()
current = get_dataset().data
before_report, after_report = get_original_quality(), get_quality()

st.caption(
    "Cada operação é pré-visualizada e só é aplicada quando você confirma. A base original "
    "nunca é alterada: a base tratada é refeita a partir dela e da lista de operações, por "
    "isso desfazer volta exatamente ao estado anterior. Todas as páginas passam a analisar "
    "a base tratada."
)

cols = st.columns(4)
cols[0].metric(
    "Registros",
    fmt_int(len(current)),
    delta=len(current) - len(original.data) if operations else None,
    delta_color="off",
)
cols[1].metric("Operações", fmt_int(len(operations)))
n_imputed = treatment.n_imputed if treatment else 0
cols[2].metric(
    "Células imputadas",
    fmt_int(n_imputed),
    help="Células ausentes preenchidas por imputação e ainda presentes na base tratada.",
)
if after_report.score.calculable and before_report.score.calculable:
    delta = after_report.score.value - before_report.score.value
    cols[3].metric(
        "Data Quality Score",
        fmt_score(after_report.score.value),
        delta=fmt_num(delta, 1) if operations else None,
        help="DQS da base tratada; a variação é em relação à base original.",
    )

new_tab, history_tab, compare_tab = st.tabs(
    ["Nova operação", f"Histórico ({len(operations)})", "Antes e depois"]
)


def _kind(column: str) -> DataKind:
    return base[column].kind


def _build_operation():
    """Monta a operação a partir dos controles; devolve (operação, observação)."""
    choice = st.selectbox(
        "Operação", list(OPERATIONS), format_func=OPERATIONS.get, key="treat_operation"
    )
    columns = list(current.columns)
    text_columns = [c for c in columns if _kind(c) is DataKind.TEXT]
    typed_columns = [c for c in columns if _kind(c) is not DataKind.TEXT]
    date_columns = [c for c in columns if _kind(c) is DataKind.DATE]

    def pick(options: list[str], label: str = "Coluna") -> str | None:
        if not options:
            st.info("Nenhuma coluna compatível com esta operação.", icon=":material/info:")
            return None
        return st.selectbox(label, options, key=f"treat_column_{choice}")

    if choice == "duplicados":
        default = [c for c in get_quality_config().key_columns if c in columns]
        key = st.multiselect(
            "Chave (opcional)",
            columns,
            default=default,
            key="treat_key",
            placeholder="Nenhuma: comparar registros inteiros",
            help="Sem chave, compara registros inteiros. Com chave, mantém o primeiro "
            "registro de cada chave. Mesmo critério da dimensão Unicidade.",
        )
        return RemoveDuplicates(tuple(key)), None

    if choice == "remover":
        column = pick(columns)
        if column is None:
            return None, None
        conditions = list(RowCondition)
        if _kind(column) not in (
            DataKind.INTEGER,
            DataKind.DECIMAL,
            DataKind.DATE,
            DataKind.DATETIME,
        ):
            conditions = [
                c for c in conditions if c not in (RowCondition.LESS, RowCondition.GREATER)
            ]
        if _kind(column) is DataKind.TEXT:
            conditions.remove(RowCondition.NONCONFORMING)
        condition = st.radio(
            "Condição", conditions, format_func=lambda c: f"{column} {c}", key="treat_condition"
        )
        value = None
        if condition.needs_value:
            value = st.text_input(
                "Valor",
                key="treat_condition_value",
                help="No formato da coluna (por exemplo, 1.234,5 ou 31/12/2024).",
            )
            if not value.strip():
                return None, None
        return RemoveRows(column, condition, value), None

    if choice == "imputar":
        column = pick(columns)
        if column is None:
            return None, None
        methods = list(ImputationMethod)
        if _kind(column) not in (DataKind.INTEGER, DataKind.DECIMAL):
            methods = [ImputationMethod.MODE, ImputationMethod.CONSTANT]
        method = st.radio(
            "Valor de preenchimento",
            methods,
            format_func=lambda m: m.capitalize(),
            horizontal=True,
            key="treat_method",
        )
        constant = None
        if method is ImputationMethod.CONSTANT:
            constant = st.text_input("Valor", key="treat_constant")
            if not constant.strip():
                return None, None
        proposal = propose_imputation(current, base, column, method, constant)
        note = proposal.note
        if proposal.n_missing == 0:
            note = (note + " " if note else "") + "A coluna não tem valores ausentes."
        return proposal.operation, note

    if choice == "nao_conformes":
        column = pick(typed_columns)
        return (MarkNonconformingMissing(column), None) if column else (None, None)

    if choice == "espacos":
        column = pick(text_columns + typed_columns)
        return (TrimSpaces(column), None) if column else (None, None)

    if choice == "variantes":
        column = pick(text_columns)
        return (UnifyVariants(column), None) if column else (None, None)

    if choice == "caixa":
        column = pick(text_columns)
        if column is None:
            return None, None
        mode = st.radio("Caixa", list(CaseMode), horizontal=True, key="treat_case")
        return ChangeCase(column, mode), None

    if choice == "substituir":
        column = pick(columns)
        if column is None:
            return None, None
        distinct = current[column].dropna().str.strip().value_counts()
        if len(distinct) <= MAX_DISTINCT_CHOICES:
            old = st.selectbox(
                "Valor atual",
                list(distinct.index),
                format_func=lambda v: f"{v} ({fmt_int(int(distinct[v]))})",
                key="treat_old",
            )
        else:
            old = st.text_input("Valor atual (exato)", key="treat_old_text")
        new = st.text_input(
            "Novo valor", key="treat_new", help="Deixe vazio para tornar as células ausentes."
        )
        if not old:
            return None, None
        return ReplaceValue(column, old, new), None

    if choice == "datas":
        column = pick(date_columns)
        return (StandardizeDates(column), None) if column else (None, None)
    return None, None


with new_tab:
    if len(operations) >= MAX_OPERATIONS:
        st.warning(f"Limite de {MAX_OPERATIONS} operações atingido.", icon=":material/block:")
    else:
        try:
            operation, note = _build_operation()
            step = None
            if operation is not None:
                _, step, _ = apply_operation(current, base, operation)
        except ValueError as error:
            operation, step = None, None
            st.error(str(error), icon=":material/error:")
        if operation is not None and step is not None:
            st.markdown(f"**Pré-visualização:** {operation.describe()}")
            if note:
                st.caption(note)
            effect = st.columns(3)
            effect[0].metric("Registros removidos", fmt_int(step.rows_removed))
            effect[1].metric("Células alteradas", fmt_int(step.cells_changed))
            effect[2].metric("Células imputadas", fmt_int(step.cells_imputed))
            if not step.examples.empty:
                st.dataframe(
                    step.examples.rename(
                        columns={
                            "registro": "Registro",
                            "coluna": "Coluna",
                            "antes": "Antes",
                            "depois": "Depois",
                        }
                    ).fillna("(ausente)"),
                    hide_index=True,
                    width="stretch",
                )
                if step.cells_changed > len(step.examples):
                    st.caption(f"Exibidas as primeiras {len(step.examples)} alterações.")
            if step.removed:
                st.caption(
                    "Registros removidos (posição na base original): "
                    + ", ".join(fmt_int(r) for r in step.removed)
                    + (" …" if step.rows_removed > len(step.removed) else "")
                )
            if not step.changed_anything:
                st.info("A operação não altera a base.", icon=":material/info:")
            elif st.button("Confirmar e aplicar", type="primary", icon=":material/check:"):
                set_operations([*operations, operation])
                st.toast("Operação aplicada.", icon=":material/check:")
                st.rerun()

with history_tab:
    if not operations:
        st.caption("Nenhuma operação aplicada. A base ativa é a original.")
    else:
        st.dataframe(
            pd.DataFrame(
                {
                    "Nº": range(1, len(treatment.steps) + 1),
                    "Operação": [s.operation.describe() for s in treatment.steps],
                    "Registros removidos": [fmt_int(s.rows_removed) for s in treatment.steps],
                    "Células alteradas": [fmt_int(s.cells_changed) for s in treatment.steps],
                    "Células imputadas": [fmt_int(s.cells_imputed) for s in treatment.steps],
                }
            ),
            hide_index=True,
            width="stretch",
        )
        left, right = st.columns(2)
        if left.button("Desfazer a última operação", icon=":material/undo:"):
            set_operations(operations[:-1])
            st.toast("Última operação desfeita.", icon=":material/undo:")
            st.rerun()
        with right.popover("Descartar todo o tratamento", icon=":material/restart_alt:"):
            st.caption("Todas as operações serão removidas e a base volta a ser a original.")
            if st.button("Descartar", type="primary"):
                set_operations([])
                st.rerun()
        st.caption(
            "As operações são reaplicadas em ordem a partir da base original; a ordem importa "
            "(por exemplo, corrigir não conformes antes de imputar)."
        )
    with st.expander("Carregar um histórico de tratamento (JSON)"):
        st.caption(
            "Reaplica as operações de um histórico baixado na página Relatórios, em ordem, "
            "sobre a base original. O tratamento atual é substituído."
        )
        uploaded = st.file_uploader("Histórico", type=["json"], key="treat_history_upload")
        if uploaded is not None:
            if uploaded.size > MAX_HISTORY_BYTES:
                st.error("O arquivo passa de 200 KB.", icon=":material/error:")
            else:
                try:
                    loaded = operations_from_json(uploaded.getvalue().decode("utf-8"))
                    preview = apply_operations(original.data, base, loaded)
                except (HistoryError, ValueError, UnicodeDecodeError) as error:
                    st.error(f"Não foi possível usar o histórico: {error}", icon=":material/error:")
                else:
                    removed = sum(s.rows_removed for s in preview.steps)
                    changed = sum(s.cells_changed for s in preview.steps)
                    st.caption(
                        f"{len(loaded)} operações · {fmt_int(removed)} registros removidos · "
                        f"{fmt_int(changed)} células alteradas nesta base."
                    )
                    if st.button("Aplicar o histórico do arquivo", type="primary"):
                        set_operations(loaded)
                        st.rerun()

with compare_tab:
    if not operations:
        st.caption("Aplique uma operação para comparar a base original com a tratada.")
    else:

        def fmt_value(value, medida: str) -> str:
            if value is None or pd.isna(value):
                return NOT_APPLICABLE
            if medida.startswith(("Registros", "Células", "n válido")):
                return fmt_int(int(value))
            return fmt_num(float(value))

        overview = compare_overview(original.data, current, n_imputed)
        quality = compare_quality(before_report, after_report)
        rows = []
        for _, r in overview.iterrows():
            rows.append(
                {
                    "Medida": r["medida"],
                    "Original": fmt_value(r["antes"], r["medida"]),
                    "Tratada": fmt_value(r["depois"], r["medida"]),
                }
            )
        for _, r in quality.iterrows():
            rows.append(
                {
                    "Medida": r["medida"],
                    "Original": NOT_APPLICABLE if pd.isna(r["antes"]) else fmt_score(r["antes"]),
                    "Tratada": NOT_APPLICABLE if pd.isna(r["depois"]) else fmt_score(r["depois"]),
                }
            )
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        if n_imputed:
            st.caption(
                f"{fmt_int(n_imputed)} células imputadas ({fmt_pct(treatment.imputed_share)} "
                "da base tratada). O DQS sobe com a imputação, mas o dado imputado é uma "
                "estimativa, não uma observação: leve isso em conta ao interpretar as análises."
            )

        quantitative = [c for c in base.columns if base[c].stat_kind in QUANTITATIVE]
        if quantitative:
            st.markdown("**Variáveis quantitativas**")
            chosen = st.multiselect(
                "Variáveis", quantitative, default=quantitative[:3], key="treat_compare_columns"
            )
            if chosen:
                before_typed = convert(original.data, base).data
                table = compare_numeric(before_typed, get_typed().data, chosen)
                table["Original"] = [
                    fmt_value(v, m) for v, m in zip(table["antes"], table["medida"], strict=True)
                ]
                table["Tratada"] = [
                    fmt_value(v, m) for v, m in zip(table["depois"], table["medida"], strict=True)
                ]
                st.dataframe(
                    table.rename(columns={"coluna": "Variável", "medida": "Medida"})[
                        ["Variável", "Medida", "Original", "Tratada"]
                    ],
                    hide_index=True,
                    width="stretch",
                )
                st.caption(
                    "Imputar pela média preserva a média, mas reduz o desvio-padrão; remover "
                    "registros muda o n válido. Compare antes de seguir com as análises."
                )
