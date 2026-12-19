"""Validação de Dados: regras do usuário, ocorrências, severidade e sugestões de tratamento."""

import pandas as pd
import streamlit as st

from alexweb_core.validation import (
    APPLIES_TO,
    PRESET_PATTERNS,
    TEMPORAL,
    Rule,
    RuleError,
    RuleKind,
    Severity,
    check_rule,
    rules_from_json,
    rules_to_json,
    suggest_rules,
)
from ui.dataset_view import fmt_int
from ui.layout import page_header
from ui.registry import page_by_key
from ui.state import (
    get_dataset,
    get_rule_results,
    get_rules,
    get_schema,
    is_schema_confirmed,
    set_rules,
)
from ui.stats_view import fmt_pct, schema_notice

MAX_RULE_FILE_BYTES = 200 * 1024
CUSTOM_PATTERN = "personalizado (expressão regular)"
SEVERITY_ICONS = {Severity.LOW: "⚪", Severity.MEDIUM: "🟠", Severity.HIGH: "🔴"}


def add_rules(new: list[Rule]) -> int:
    """Acrescenta regras que ainda não existem; devolve quantas foram acrescentadas."""
    current = get_rules()
    added = [rule for rule in new if rule not in current]
    set_rules(current + added)
    return len(added)


def rule_form(schema) -> None:
    """Formulário de uma regra. Os parâmetros mudam conforme o tipo de regra escolhido."""
    columns = list(schema.columns)
    left, middle, right = st.columns([2, 2, 1])
    column = left.selectbox("Coluna", columns, key="rule_column")
    kind_of_column = schema[column].kind
    kinds = [
        k for k, accepted in APPLIES_TO.items() if accepted is None or kind_of_column in accepted
    ]
    kind = middle.selectbox(
        "Regra",
        kinds,
        format_func=str,
        key="rule_kind",
        help=f"Regras compatíveis com o tipo da coluna ({kind_of_column}).",
    )
    severity = right.selectbox(
        "Severidade",
        list(Severity),
        index=1,
        format_func=str,
        key="rule_severity",
        help="Ordena os problemas e, se alta, gera alerta ao lado do DQS. Não altera a nota.",
    )

    params: dict = {}
    if kind is RuleKind.RANGE:
        low, high = st.columns(2)
        if kind_of_column in TEMPORAL:
            minimum = low.date_input("A partir de", value=None, format="DD/MM/YYYY")
            maximum = high.date_input("Até", value=None, format="DD/MM/YYYY")
            params = {
                "minimum": minimum.isoformat() if minimum else None,
                "maximum": maximum.isoformat() if maximum else None,
            }
        else:
            params = {
                "minimum": low.number_input("Mínimo", value=None, format="%g"),
                "maximum": high.number_input("Máximo", value=None, format="%g"),
            }
        st.caption("Limites inclusivos. Deixe um deles vazio para um intervalo aberto.")
    elif kind is RuleKind.ALLOWED:
        text = st.text_area(
            "Valores permitidos (um por linha)",
            key="rule_allowed",
            help="Espaços nas pontas são ignorados.",
        )
        params = {
            "allowed": tuple(dict.fromkeys(v.strip() for v in text.splitlines() if v.strip())),
            "case_sensitive": st.checkbox("Diferenciar maiúsculas e minúsculas", value=False),
        }
    elif kind is RuleKind.PATTERN:
        preset = st.selectbox("Formato", [*PRESET_PATTERNS, CUSTOM_PATTERN], key="rule_preset")
        if preset == CUSTOM_PATTERN:
            pattern = st.text_input(
                "Expressão regular",
                key="rule_pattern",
                help="O valor inteiro deve atender à expressão. Repetições aninhadas, como "
                "(a+)+, não são aceitas.",
            )
        else:
            pattern = PRESET_PATTERNS[preset]
            st.caption(f"Expressão: `{pattern}`")
        params = {"pattern": pattern}
    elif kind in (RuleKind.CPF, RuleKind.CNPJ, RuleKind.CEP):
        st.caption(
            "Confere formato e dígitos verificadores (o CEP não tem verificador). CNPJ "
            "alfanumérico aceito."
        )

    if st.button("Adicionar regra", type="primary", icon=":material/add:"):
        rule = Rule(kind=kind, column=column, severity=severity, **params)
        try:
            check_rule(rule, schema)
        except RuleError as error:
            st.error(str(error), icon=":material/error:")
            return
        if add_rules([rule]):
            st.rerun()
        st.info("Essa regra já existe.")


def results_table(results) -> pd.DataFrame:
    rows = []
    for r in results:
        if r.error:
            status = f"não aplicada: {r.error}"
        elif r.count:
            status = "não atendida"
        else:
            status = "atendida"
        rows.append(
            {
                "Severidade": f"{SEVERITY_ICONS[r.rule.severity]} {r.rule.severity}",
                "Coluna": r.rule.column,
                "Regra": r.rule.label,
                "Verificados": fmt_int(r.checked),
                "Ocorrências": fmt_int(r.count),
                "% dos verificados": fmt_pct(r.share) if r.share is not None else "—",
                "Situação": status,
            }
        )
    return pd.DataFrame(rows)


page = page_by_key("validacao")
page_header(page)

dataset = get_dataset()
if dataset is None:
    st.info("Nenhuma base carregada. Importe um arquivo para começar.", icon=":material/upload:")
    st.page_link("views/importacao.py", label="Ir para a Importação", icon=":material/upload_file:")
    st.stop()

schema_notice(is_schema_confirmed())
schema = get_schema()
st.info(
    "Uma regra atendida indica **conformidade com a regra**, não que o dado seja verdadeiro. "
    "CPF, CNPJ e CEP **estruturalmente válidos** têm formato e dígitos verificadores "
    "corretos, mas isso **não confirma que existam** ou pertençam a quem os informou.",
    icon=":material/info:",
)

rules = get_rules()
results = get_rule_results()

if rules:
    failed = [r for r in results if r.count]
    cols = st.columns(4)
    cols[0].metric("Regras", fmt_int(len(rules)))
    cols[1].metric("Atendidas", fmt_int(sum(r.passed for r in results)))
    cols[2].metric("Não atendidas", fmt_int(len(failed)))
    cols[3].metric(
        "Ocorrências",
        fmt_int(sum(r.count for r in results)),
        help="Soma das ocorrências de cada regra. Na nota de Validade, uma célula que viola "
        "várias regras conta uma vez.",
    )
    st.dataframe(results_table(results), hide_index=True, width="stretch")
    for r in failed:
        occurrences = "ocorrência" if r.count == 1 else "ocorrências"
        with st.expander(f"{r.rule.column} · {r.rule.label} · {fmt_int(r.count)} {occurrences}"):
            st.markdown(f"**Sugestão de tratamento:** {r.rule.suggestion}")
            st.dataframe(
                pd.DataFrame(
                    {
                        "Valor não conforme": r.examples["valor"].map(lambda v: f"“{v}”"),
                        "Ocorrências": r.examples["ocorrencias"].map(fmt_int),
                    }
                ),
                hide_index=True,
                width="stretch",
            )
            st.caption("Os valores mais frequentes, até 10.")
    st.page_link(
        "views/qualidade.py",
        label="As regras entram na nota de Validade do Data Quality Score",
        icon=":material/verified:",
    )
else:
    st.caption(
        "Nenhuma regra definida. Adote as regras sugeridas abaixo ou crie as suas. O tipo "
        "de cada coluna, definido no esquema, já é verificado sempre."
    )

suggestions = [s for s in suggest_rules(dataset.data, schema) if s.rule not in rules]
with st.expander(
    f"Regras sugeridas ({len(suggestions)})",
    expanded=not rules and bool(suggestions),
    icon=":material/lightbulb:",
):
    if not suggestions:
        st.caption("Nenhuma sugestão nova para esta base.")
    else:
        st.caption(
            "Sugestões a partir do tipo, do nome e da forma dos valores de cada coluna. "
            "Nenhuma é aplicada sem a sua escolha."
        )
        labels = [f"{s.rule.column} · {s.rule.label} — {s.reason}" for s in suggestions]
        chosen = st.multiselect("Escolha as regras", labels, default=labels, key="suggested")
        if st.button("Adotar as regras escolhidas", disabled=not chosen):
            add_rules(
                [s.rule for s, label in zip(suggestions, labels, strict=True) if label in chosen]
            )
            st.rerun()

with st.expander(
    "Criar regra", expanded=not suggestions and not rules, icon=":material/add_circle:"
):
    rule_form(schema)

if rules:
    with st.expander("Remover regras", icon=":material/delete:"):
        labels = [f"{i + 1}. {r.column} · {r.label}" for i, r in enumerate(rules)]
        remove = st.multiselect("Regras a remover", labels)
        left, right = st.columns(2)
        if left.button("Remover selecionadas", disabled=not remove):
            set_rules([r for r, label in zip(rules, labels, strict=True) if label not in remove])
            st.rerun()
        if right.button("Remover todas"):
            set_rules([])
            st.rerun()

with st.expander("Salvar ou carregar regras", icon=":material/save:"):
    st.caption(
        "As regras ficam só nesta sessão. Salve-as em um arquivo JSON para reaplicá-las a "
        "outra base com as mesmas colunas."
    )
    st.download_button(
        "Baixar regras (JSON)",
        rules_to_json(rules),
        file_name="regras_alexweb.json",
        mime="application/json",
        disabled=not rules,
        icon=":material/download:",
    )
    uploaded = st.file_uploader("Carregar regras (JSON)", type=["json"], key="rules_file")
    if uploaded is not None and st.button("Aplicar as regras do arquivo"):
        if uploaded.size > MAX_RULE_FILE_BYTES:
            st.error("O arquivo de regras deve ter até 200 KB.")
        else:
            try:
                loaded = rules_from_json(uploaded.getvalue().decode("utf-8", errors="replace"))
            except RuleError as error:
                st.error(str(error), icon=":material/error:")
            else:
                add_rules(loaded)
                st.rerun()
