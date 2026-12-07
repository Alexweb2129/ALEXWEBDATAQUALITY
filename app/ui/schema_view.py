"""Tela do esquema: revisão, perguntas sobre ambiguidades e confirmação.

Toda regra de interpretação está no núcleo (``alexweb_core.schema``). Aqui só se monta a
tabela editável, se compara o que o usuário alterou e se chama ``evaluate_column``.
"""

from dataclasses import replace

import pandas as pd
import streamlit as st

from alexweb_core.ingestion import ImportResult
from alexweb_core.schema import (
    ColumnSchema,
    DataKind,
    DatasetSchema,
    DateOrder,
    NumberFormat,
    StatKind,
    evaluate_column,
)
from alexweb_core.schema.parsers import parse_dates, parse_number
from ui.dataset_view import fmt_int
from ui.state import get_typed, reset_schema, schema_version, set_schema

NUMERIC = (DataKind.INTEGER, DataKind.DECIMAL)
TEMPORAL = (DataKind.DATE, DataKind.DATETIME)
MAX_ORDINAL_CATEGORIES = 30
PREVIEW_ROWS = 100
NOT_APPLICABLE = "—"

_EDITABLE = ("Tipo", "Natureza", "Formato numérico", "Ordem das datas")


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}".replace(".", ",")


def _schema_table(schema: DatasetSchema) -> pd.DataFrame:
    rows = []
    for column in schema:
        rows.append(
            {
                "Coluna": column.name,
                "Tipo": str(column.kind),
                "Natureza": str(column.stat_kind),
                "Formato numérico": str(column.number_format) if column.number_format else None,
                "Ordem das datas": str(column.date_order) if column.date_order else None,
                "Conformidade": column.conformity,
                "Não conformes": column.n_nonconforming,
                "Exemplos não conformes": ", ".join(column.nonconforming_examples),
                "Justificativa": column.reason,
                "Origem": "usuário" if column.user_defined else "automática",
            }
        )
    table = pd.DataFrame(rows)
    # O editor do Streamlit exibe "None" em células vazias; "—" indica "não se aplica".
    for name in ("Formato numérico", "Ordem das datas"):
        table[name] = table[name].fillna(NOT_APPLICABLE)
    return table


def _filled(value: object) -> bool:
    return not pd.isna(value) and value not in ("", NOT_APPLICABLE)


def _apply_edits(
    data: pd.DataFrame, schema: DatasetSchema, before: pd.DataFrame, after: pd.DataFrame
) -> DatasetSchema | None:
    """Recalcula as colunas alteradas na tabela; ``None`` se nada mudou."""
    changed = (before[list(_EDITABLE)].fillna("") != after[list(_EDITABLE)].fillna("")).any(axis=1)
    if not changed.any():
        return None
    columns = dict(schema.columns)
    for position in changed[changed].index:
        old, new = before.loc[position], after.loc[position]
        name = old["Coluna"]
        kind = DataKind(new["Tipo"])
        # Se só o tipo mudou, a natureza volta a ser sugerida para o novo tipo.
        stat_kind = StatKind(new["Natureza"]) if new["Natureza"] != old["Natureza"] else None
        if stat_kind is None and kind is schema[name].kind:
            stat_kind = schema[name].stat_kind
        number_format = (
            NumberFormat(new["Formato numérico"])
            if kind in NUMERIC and _filled(new["Formato numérico"])
            else (NumberFormat.BR if kind in NUMERIC else None)
        )
        date_order = (
            DateOrder(new["Ordem das datas"])
            if kind in TEMPORAL and _filled(new["Ordem das datas"])
            else (DateOrder.DMY if kind in TEMPORAL else None)
        )
        columns[name] = evaluate_column(
            data[name],
            name,
            kind,
            stat_kind,
            number_format,
            date_order,
            schema[name].category_order,
        )
    return DatasetSchema(columns)


def _update_column(schema: DatasetSchema, column: ColumnSchema) -> None:
    columns = dict(schema.columns)
    columns[column.name] = column
    set_schema(DatasetSchema(columns))


# --- Perguntas sobre ambiguidades -----------------------------------------------------------


def _first_example(series: pd.Series, pattern: str) -> str | None:
    values = series.dropna()
    found = values[values.str.contains(pattern, regex=True)]
    return None if found.empty else str(found.iloc[0]).strip()


def _number_pt(value: float) -> str:
    """Número escrito no padrão brasileiro, para comparação lado a lado."""
    text = f"{value:,}" if isinstance(value, int) else f"{value:,.6f}".rstrip("0").rstrip(".")
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def _number_question(data: pd.DataFrame, column: ColumnSchema) -> NumberFormat:
    example = _first_example(data[column.name], r"[.,]") or "1.234"

    def describe(fmt: NumberFormat) -> str:
        value = parse_number(example, fmt)
        if value is None:
            return f"{fmt}: “{example}” não é um número válido"
        return f"{fmt}: “{example}” vale {_number_pt(value)}"

    options = [NumberFormat.BR, NumberFormat.INTL]
    return st.radio(
        f"Como devem ser lidos os números da coluna **{column.name}**?",
        options,
        index=options.index(column.number_format),
        format_func=describe,
        key=f"amb_num_{column.name}_{schema_version()}",
    )


def _date_question(data: pd.DataFrame, column: ColumnSchema) -> DateOrder:
    example = _first_example(data[column.name], r"^\s*\d{1,2}[/.-]\d{1,2}[/.-]\d{4}") or ""

    def describe(order: DateOrder) -> str:
        parsed = parse_dates(pd.Series([example], dtype="string"), order).iloc[0]
        shown = "data inválida" if pd.isna(parsed) else parsed.strftime("%d de %B de %Y")
        return f"{order}: “{example}” → {_month_pt(shown)}"

    options = [DateOrder.DMY, DateOrder.MDY]
    return st.radio(
        f"Como devem ser lidas as datas da coluna **{column.name}**?",
        options,
        index=options.index(column.date_order),
        format_func=describe,
        key=f"amb_date_{column.name}_{schema_version()}",
    )


_MONTHS = dict(
    zip(
        [
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ],
        [
            "janeiro",
            "fevereiro",
            "março",
            "abril",
            "maio",
            "junho",
            "julho",
            "agosto",
            "setembro",
            "outubro",
            "novembro",
            "dezembro",
        ],
        strict=True,
    )
)


def _month_pt(text: str) -> str:
    for english, portuguese in _MONTHS.items():
        text = text.replace(english, portuguese)
    return text.lstrip("0")


def ambiguity_questions(data: pd.DataFrame, schema: DatasetSchema) -> None:
    """Pergunta ao usuário como interpretar as colunas ambíguas."""
    pending = [schema[name] for name in schema.ambiguous_columns]
    if not pending:
        return
    with st.container(border=True):
        st.markdown(
            f"**:material/help: {len(pending)} coluna(s) precisam da sua confirmação**  \n"
            "Os valores abaixo admitem duas leituras. Escolha a correta para a sua base."
        )
        answers = {}
        for column in pending:
            if column.kind in TEMPORAL:
                answers[column.name] = ("date", _date_question(data, column))
            else:
                answers[column.name] = ("number", _number_question(data, column))
        if st.button("Confirmar interpretação", icon=":material/check:"):
            columns = dict(schema.columns)
            for name, (question, answer) in answers.items():
                current = schema[name]
                columns[name] = evaluate_column(
                    data[name],
                    name,
                    current.kind,
                    current.stat_kind,
                    number_format=answer if question == "number" else current.number_format,
                    date_order=answer if question == "date" else current.date_order,
                )
                if question == "number" and answer is NumberFormat.INTL:
                    # "1.234" é decimal no formato internacional; o tipo pode mudar.
                    columns[name] = _best_numeric(data, columns[name])
            set_schema(DatasetSchema(columns))
            st.rerun()


def _best_numeric(data: pd.DataFrame, column: ColumnSchema) -> ColumnSchema:
    """Entre inteiro e decimal, mantém o tipo com maior conformidade."""
    alternative = DataKind.DECIMAL if column.kind is DataKind.INTEGER else DataKind.INTEGER
    other = evaluate_column(
        data[column.name], column.name, alternative, number_format=column.number_format
    )
    if other.n_conforming > column.n_conforming:
        return other
    return column


# --- Variáveis ordinais -------------------------------------------------------------------


def ordinal_editor(data: pd.DataFrame, schema: DatasetSchema) -> None:
    """Permite informar a ordem das categorias das variáveis ordinais."""
    ordinals = [c for c in schema if c.stat_kind is StatKind.ORDINAL]
    if not ordinals:
        return
    st.markdown("##### Ordem das categorias")
    for column in ordinals:
        categories = sorted(data[column.name].dropna().unique().tolist())
        if len(categories) > MAX_ORDINAL_CATEGORIES:
            st.warning(
                f"**{column.name}** tem {len(categories)} categorias; a ordenação manual está "
                f"disponível até {MAX_ORDINAL_CATEGORIES}. Considere outra natureza."
            )
            continue
        chosen = st.multiselect(
            f"**{column.name}**: selecione as categorias da menor para a maior",
            categories,
            default=list(column.category_order or ()),
            key=f"ordinal_{column.name}_{schema_version()}",
        )
        missing = [c for c in categories if c not in chosen]
        if chosen and not missing and tuple(chosen) != column.category_order:
            _update_column(schema, replace(column, category_order=tuple(chosen), notes=()))
            st.rerun()
        if missing and chosen:
            st.caption(f"Faltam {len(missing)} categoria(s): {', '.join(missing[:10])}")
        elif column.category_order:
            st.caption("Ordem: " + " < ".join(column.category_order))


# --- Tela principal ----------------------------------------------------------------------


def schema_editor(dataset: ImportResult, schema: DatasetSchema) -> None:
    """Tabela editável do esquema, alertas e confirmação."""
    data = dataset.data
    n_user = sum(c.user_defined for c in schema)
    n_alerts = sum(bool(c.notes) for c in schema)
    cols = st.columns(4)
    cols[0].metric("Colunas", fmt_int(len(schema)))
    cols[1].metric(
        "Quantitativas",
        fmt_int(sum(c.stat_kind in (StatKind.DISCRETE, StatKind.CONTINUOUS) for c in schema)),
    )
    cols[2].metric("Com alertas", fmt_int(n_alerts))
    cols[3].metric("Alteradas por você", fmt_int(n_user))

    if schema.confirmed:
        st.success(
            "Esquema confirmado. As análises usarão estes tipos.", icon=":material/verified:"
        )
    else:
        st.info(
            "Revise a classificação sugerida. Altere o **tipo** ou a **natureza** de qualquer "
            "coluna diretamente na tabela e, ao final, confirme o esquema.",
            icon=":material/edit_note:",
        )

    ambiguity_questions(data, schema)

    table = _schema_table(schema)
    edited = st.data_editor(
        table,
        key=f"schema_editor_{schema_version()}",
        hide_index=True,
        width="stretch",
        disabled=[c for c in table.columns if c not in _EDITABLE],
        column_config={
            "Coluna": st.column_config.TextColumn(pinned=True),
            "Tipo": st.column_config.SelectboxColumn(
                options=[str(k) for k in DataKind], required=True
            ),
            "Natureza": st.column_config.SelectboxColumn(
                options=[str(k) for k in StatKind],
                required=True,
                help="Incompatível com o tipo? A natureza sugerida é usada e um alerta é exibido.",
            ),
            "Formato numérico": st.column_config.SelectboxColumn(
                options=[NOT_APPLICABLE, *(str(f) for f in NumberFormat)],
                help="Só se aplica a inteiros e decimais. Brasileiro: 1.234,56.",
            ),
            "Ordem das datas": st.column_config.SelectboxColumn(
                options=[NOT_APPLICABLE, *(str(o) for o in DateOrder)],
                help="Só se aplica a datas escritas como 03/04/2024.",
            ),
            "Conformidade": st.column_config.ProgressColumn(
                format="percent",
                min_value=0.0,
                max_value=1.0,
                help="Proporção dos valores preenchidos compatíveis com o tipo.",
            ),
            "Não conformes": st.column_config.NumberColumn(format="localized"),
            "Exemplos não conformes": st.column_config.TextColumn(width="medium"),
            "Justificativa": st.column_config.TextColumn(width="large"),
        },
    )
    updated = _apply_edits(data, schema, table, edited)
    if updated is not None:
        set_schema(updated)
        st.rerun()

    alerts = [(c.name, note) for c in schema for note in c.notes]
    if alerts:
        with st.expander(f"Alertas ({len(alerts)})", icon=":material/warning:"):
            for name, note in alerts:
                st.markdown(f"- **{name}**: {note}")

    ordinal_editor(data, schema)

    left, right = st.columns([1, 1])
    blocked = bool(schema.ambiguous_columns)
    if not schema.confirmed and left.button(
        "Confirmar esquema",
        type="primary",
        icon=":material/verified:",
        disabled=blocked,
        help="Responda às perguntas sobre colunas ambíguas antes de confirmar."
        if blocked
        else None,
    ):
        set_schema(DatasetSchema(dict(schema.columns), confirmed=True))
        st.rerun()
    if right.button("Restaurar sugestão automática", icon=":material/restart_alt:"):
        reset_schema()
        st.rerun()


def typed_preview(schema: DatasetSchema) -> None:
    """Prévia da base convertida para os tipos do esquema."""
    typed = get_typed()
    if typed is None or typed.data.empty:
        st.info("A base não possui registros.")
        return
    only_bad = st.toggle("Mostrar apenas registros com valores não conformes")
    frame = typed.data
    if only_bad:
        frame = frame[typed.nonconforming.any(axis=1)]
        if frame.empty:
            st.success("Nenhum valor não conforme com o tipo das colunas.")
            return
    config = {}
    for column in schema:
        if column.kind is DataKind.DATE:
            config[column.name] = st.column_config.DateColumn(format="DD/MM/YYYY")
        elif column.kind is DataKind.DATETIME:
            config[column.name] = st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm:ss")
        elif column.kind in NUMERIC:
            config[column.name] = st.column_config.NumberColumn(format="localized")
    st.dataframe(frame.head(PREVIEW_ROWS), width="stretch", column_config=config)
    st.caption(
        f"Exibindo {fmt_int(min(len(frame), PREVIEW_ROWS))} de {fmt_int(len(frame))} registros. "
        "Valores não conformes aparecem como ausentes nesta visão; a base original é preservada."
    )
    counts = typed.nonconforming_by_column
    counts = counts[counts > 0]
    if not counts.empty:
        st.dataframe(
            pd.DataFrame({"Coluna": counts.index, "Valores não conformes": counts.to_numpy()}),
            hide_index=True,
        )
