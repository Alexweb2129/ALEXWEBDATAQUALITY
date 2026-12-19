"""Data Quality: as quatro dimensões, o DQS e os problemas encontrados."""

import pandas as pd
import streamlit as st

from alexweb_core.quality import DATE_FORMAT, DIMENSION_KEYS, QualityConfig
from ui.dataset_view import fmt_int
from ui.layout import page_header
from ui.quality_view import METHODOLOGY_URL, dqs_panel, findings_table, missing_chart
from ui.registry import page_by_key
from ui.state import (
    get_dataset,
    get_quality,
    get_quality_config,
    get_schema,
    is_schema_confirmed,
    set_quality_config,
)
from ui.stats_view import fmt_pct, schema_notice

DIMENSION_LABELS = {
    "completude": "Completude",
    "unicidade": "Unicidade",
    "consistencia": "Consistência",
    "validade": "Validade",
}
MAX_DUPLICATE_ROWS = 200


def configuration(columns: list[str]) -> None:
    """Chave, colunas opcionais e pesos. Aplicados só ao confirmar."""
    current = get_quality_config()
    with (
        st.expander("Configurar a avaliação", icon=":material/tune:"),
        st.form("quality_config_form", border=False),
    ):
        key = st.multiselect(
            "Chave do registro",
            columns,
            default=[c for c in current.key_columns if c in columns],
            help="Colunas que identificam um registro, como o número do pedido. Sem chave, "
            "a unicidade compara os registros inteiros.",
        )
        optional = st.multiselect(
            "Colunas opcionais",
            columns,
            default=[c for c in current.optional_columns if c in columns],
            help="Colunas em que a ausência é aceitável (por exemplo, observações). Ficam "
            "fora da completude, mas continuam listadas.",
        )
        st.markdown("**Pesos das dimensões no DQS**")
        cols = st.columns(4)
        weights = {
            k: cols[i].number_input(
                DIMENSION_LABELS[k],
                min_value=1,
                max_value=5,
                step=1,
                value=int(current.weights.get(k, 1)),
            )
            for i, k in enumerate(DIMENSION_KEYS)
        }
        st.caption(
            "Pesos iguais são uma convenção, não um resultado empírico. Dimensões não "
            "avaliáveis ficam fora da média, qualquer que seja o peso."
        )
        if st.form_submit_button("Aplicar", type="primary"):
            set_quality_config(
                QualityConfig(
                    optional_columns=tuple(optional),
                    key_columns=tuple(key),
                    weights={k: float(w) for k, w in weights.items() if w != 1},
                )
            )
            st.rerun()


page = page_by_key("qualidade")
page_header(page)

dataset = get_dataset()
if dataset is None:
    st.info("Nenhuma base carregada. Importe um arquivo para começar.", icon=":material/upload:")
    st.page_link("views/importacao.py", label="Ir para a Importação", icon=":material/upload_file:")
    st.stop()

schema_notice(is_schema_confirmed())
configuration(list(dataset.data.columns))
with st.spinner("Avaliando a qualidade..."):
    report = get_quality()
schema = get_schema()
dqs_panel(report)

summary, complete_tab, unique_tab, consistent_tab, valid_tab, method_tab = st.tabs(
    ["Problemas", "Completude", "Unicidade", "Consistência", "Validade", "Metodologia"]
)

with summary:
    st.caption(
        "Ordenados pela quantidade de ocorrências; alertas críticos primeiro. A lista indica "
        "valores **não conformes com os critérios**, não que sejam falsos."
    )
    findings_table(report.findings)

with complete_tab:
    missing = report.missing
    optional = set(report.config.optional_columns)
    left, right = st.columns([2, 3])
    with left:
        table = pd.DataFrame(
            {
                "Coluna": missing.by_column["coluna"],
                "Ausentes": missing.by_column["ausentes"].map(fmt_int),
                "%": missing.by_column["percentual"].map(fmt_pct),
                "Na completude": [
                    "não (opcional)" if c in optional else "sim"
                    for c in missing.by_column["coluna"]
                ],
            }
        )
        st.dataframe(table, hide_index=True, width="stretch")
    with right:
        st.altair_chart(missing_chart(missing.by_column), width="stretch")
    st.markdown("**Padrões de ausência**")
    st.caption(
        f"{fmt_int(missing.complete_rows)} registros completos e "
        f"{fmt_int(missing.rows_with_missing)} com ao menos um valor ausente, em "
        f"{fmt_int(missing.n_patterns)} combinações de colunas."
    )
    if not missing.patterns.empty:
        st.dataframe(
            pd.DataFrame(
                {
                    "Colunas ausentes no mesmo registro": [
                        ", ".join(c) for c in missing.patterns["colunas"]
                    ],
                    "Registros": missing.patterns["registros"].map(fmt_int),
                    "%": missing.patterns["percentual"].map(fmt_pct),
                }
            ),
            hide_index=True,
            width="stretch",
        )
    with st.expander("Por que os valores faltam? (MCAR, MAR e MNAR)"):
        st.markdown(
            "- **MCAR** (ausência completamente aleatória): a falta não depende de nada, "
            "como uma ficha perdida ao acaso.\n"
            "- **MAR** (ausência aleatória condicionada): a falta depende de outras colunas "
            "observadas, como a satisfação menos respondida em um canal de venda.\n"
            "- **MNAR** (ausência não aleatória): a falta depende do próprio valor, como "
            "rendas altas menos informadas.\n\n"
            "Os padrões acima ajudam a levantar hipóteses, mas **o mecanismo não pode ser "
            "identificado só pelos dados**: depende de como eles foram coletados. A escolha "
            "do tratamento (v0.7) depende dessa avaliação."
        )

with unique_tab:
    detail = report.uniqueness
    if detail.key:
        st.markdown(
            f"Chave: **{', '.join(detail.key)}**. Registros com a chave incompleta "
            f"ficam fora: {fmt_int(detail.excluded)}."
        )
    else:
        st.markdown(
            "Sem chave definida: são comparados os **registros inteiros**. Registros "
            f"totalmente vazios ficam fora: {fmt_int(detail.excluded)}. Defina uma chave em "
            "*Configurar a avaliação*."
        )
    if detail.repeated.empty:
        st.success("Nenhuma repetição encontrada.", icon=":material/check_circle:")
    else:
        st.caption(
            f"{fmt_int(len(detail.repeated))} repetições em {fmt_int(detail.groups)} grupos. "
            "Abaixo, todos os registros envolvidos (o primeiro de cada grupo não conta como "
            "repetição). O número à esquerda é a posição do registro na base."
        )
        rows = dataset.data.loc[detail.involved]
        order = list(detail.key) if detail.key else list(rows.columns)
        rows = rows.sort_values(order, kind="stable").head(MAX_DUPLICATE_ROWS)
        shown = rows.astype(object).where(rows.notna(), "(ausente)")
        st.dataframe(shown.set_axis(rows.index + 1), width="stretch")

with consistent_tab:
    detail = report.consistency
    if not detail.checked_columns:
        st.caption("Não há colunas de texto ou de data para verificar.")
    else:
        st.caption(
            "Verificações automáticas: espaços extras e variantes de caixa ou acento em "
            "colunas de texto; formato diferente do predominante em colunas de data. A forma "
            "predominante é a mais frequente; em caso de empate, a que aparece primeiro."
        )
        st.caption(f"Colunas verificadas: {', '.join(detail.checked_columns)}.")
        counts = detail.counts[detail.counts["celulas"] > 0]
        if counts.empty:
            st.success("Nenhuma inconsistência encontrada.", icon=":material/check_circle:")
        else:
            st.dataframe(
                pd.DataFrame(
                    {
                        "Coluna": counts["coluna"],
                        "Verificação": counts["verificacao"],
                        "Células": counts["celulas"].map(fmt_int),
                    }
                ),
                hide_index=True,
                width="stretch",
            )
        if not detail.examples.empty:
            st.markdown("**Exemplos**")
            examples = detail.examples
            st.dataframe(
                pd.DataFrame(
                    {
                        "Coluna": examples["coluna"],
                        "Verificação": examples["verificacao"],
                        "Valor": examples["valor"].map(lambda v: f"“{v}”"),
                        "Forma de referência": [
                            ref if check == DATE_FORMAT else f"“{ref}”"
                            for ref, check in zip(
                                examples["predominante"], examples["verificacao"], strict=True
                            )
                        ],
                        "Ocorrências": examples["ocorrencias"].map(fmt_int),
                    }
                ),
                hide_index=True,
                width="stretch",
            )
            if (examples["verificacao"] == DATE_FORMAT).any():
                st.caption("Formato de data: AAAA = ano com 4 dígitos; N = dia, mês ou hora.")

with valid_tab:
    st.caption(
        "O **tipo de cada coluna**, definido no esquema, é verificado sempre. As regras do "
        "usuário (intervalos, listas de valores, CPF/CNPJ) são definidas na Validação de "
        "Dados. Uma célula que viola mais de uma regra conta uma vez na nota."
    )
    st.page_link("views/validacao.py", label="Definir regras", icon=":material/rule:")
    by_column = report.validity.by_column
    problems = by_column[by_column["nao_conformes"] > 0]
    if problems.empty:
        st.success(
            "Todos os valores preenchidos são conformes com o tipo da coluna.",
            icon=":material/check_circle:",
        )
    else:
        st.markdown("**Não conformes com o tipo**")
        st.dataframe(
            pd.DataFrame(
                {
                    "Coluna": problems["coluna"],
                    "Tipo": problems["tipo"],
                    "Não conformes": problems["nao_conformes"].map(fmt_int),
                    "Exemplos": [
                        ", ".join(f"“{v}”" for v in schema[c].nonconforming_examples)
                        for c in problems["coluna"]
                    ],
                }
            ),
            hide_index=True,
            width="stretch",
        )
    by_rule = report.validity.by_rule
    if not by_rule.empty:
        st.markdown("**Regras do usuário**")
        st.dataframe(
            pd.DataFrame(
                {
                    "Regra": by_rule["regra"],
                    "Ocorrências": by_rule["ocorrencias"].map(fmt_int),
                    "Alerta": by_rule["critica"].map({True: "sim", False: "não"}),
                }
            ),
            hide_index=True,
            width="stretch",
        )

with method_tab:
    st.markdown(
        "Metodologia **própria** do projeto (versão "
        f"{report.methodology_version}), inspirada nas dimensões descritas na literatura de "
        "gestão de dados. Não é um padrão estabelecido.\n\n"
        "| Dimensão | Nota | Avaliados |\n|---|---|---|\n"
        "| Completude | 1 − ausentes / células | células das colunas esperadas |\n"
        "| Unicidade | 1 − repetições / registros | registros não vazios (ou com chave completa) |\n"
        "| Consistência | 1 − células inconsistentes / células | células de texto e de data preenchidas |\n"
        "| Validade | 1 − células não conformes / células | células preenchidas |\n\n"
        "**DQS** = 100 · Σ(peso · nota) / Σ(peso), somando só as dimensões avaliáveis. "
        "Uma dimensão sem nada a avaliar fica fora da média: nunca vale 0 nem 100. Uma "
        "célula com mais de um problema na mesma dimensão conta uma vez.\n\n"
        "**Limitações:** o DQS depende da configuração e só é comparável com a mesma "
        "configuração e versão; todas as células pesam igual; ele não mede veracidade, "
        "atualidade nem acurácia."
    )
    st.link_button("Metodologia completa, com exemplo calculado à mão", METHODOLOGY_URL)
