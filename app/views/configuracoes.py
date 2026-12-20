"""Configurações: parâmetros em uso, limites da aplicação, privacidade e limpeza da sessão.

Cada parâmetro é ajustado na página em que é usado; aqui ficam o resumo e os atalhos.
"""

import sys

import streamlit as st

from alexweb_core import __version__
from alexweb_core.config import (
    CONFORMITY_THRESHOLD,
    DEFAULT_LIMITS,
    DEFAULT_MISSING_TOKENS,
    MEGABYTE,
)
from alexweb_core.quality import DIMENSION_KEYS, METHODOLOGY_VERSION
from alexweb_core.stats import OutlierMethod
from alexweb_core.treatment import MAX_OPERATIONS
from ui.dataset_view import fmt_int
from ui.layout import page_header
from ui.registry import page_by_key
from ui.state import (
    get_dataset,
    get_operations,
    get_outlier_thresholds,
    get_quality_config,
    get_rules,
    is_schema_confirmed,
)

REPO = "https://github.com/Alexweb2129/ALEXWEBDATAQUALITY"
DIMENSION_LABELS = {
    "completude": "Completude",
    "unicidade": "Unicidade",
    "consistencia": "Consistência",
    "validade": "Validade",
}
METHOD_LABELS = {
    OutlierMethod.IQR: "Regra do IQR (cercas de Tukey)",
    OutlierMethod.ZSCORE: "Escore z",
    OutlierMethod.ROBUST: "Escore z robusto (MAD)",
}


def fmt_threshold(value: float) -> str:
    return f"{value:g}".replace(".", ",")


page_header(page_by_key("configuracoes"))

dataset = get_dataset()

st.subheader("Parâmetros da análise atual")
if dataset is None:
    st.info(
        "Nenhuma base carregada. Os parâmetros abaixo são os padrões; cada um pode ser "
        "ajustado na página em que é usado, depois de importar uma base.",
        icon=":material/info:",
    )

config = get_quality_config()
weights = {key: config.weights.get(key, 1.0) for key in DIMENSION_KEYS}
thresholds = get_outlier_thresholds()

left, right = st.columns(2)
with left, st.container(border=True):
    st.markdown("**Data Quality Score**")
    st.caption(f"Metodologia versão {METHODOLOGY_VERSION}")
    st.markdown(
        "\n".join(f"- {DIMENSION_LABELS[k]}: peso {fmt_threshold(w)}" for k, w in weights.items())
    )
    keys = ", ".join(config.key_columns) if config.key_columns else "o registro inteiro"
    st.markdown(f"Chave para duplicidade: {keys}")
    optional = len(config.optional_columns)
    st.markdown(f"Colunas em que a ausência é aceitável: {optional}")
    st.page_link("views/qualidade.py", label="Ajustar na Qualidade", icon=":material/verified:")
with right, st.container(border=True):
    st.markdown("**Potenciais valores atípicos**")
    st.caption("Limiares de cada método; nenhum valor é removido automaticamente.")
    st.markdown(
        "\n".join(f"- {METHOD_LABELS[m]}: {fmt_threshold(t)}" for m, t in thresholds.items())
    )
    st.page_link("views/outliers.py", label="Ajustar em Outliers", icon=":material/scatter_plot:")

left, right = st.columns(2)
with left, st.container(border=True):
    st.markdown("**Esquema e regras**")
    if dataset is None:
        st.markdown("Sem base carregada.")
    else:
        status = "confirmado" if is_schema_confirmed() else "ainda não confirmado"
        st.markdown(f"Esquema {status}  \nRegras de validação definidas: {len(get_rules())}")
    st.page_link("views/validacao.py", label="Abrir a Validação", icon=":material/rule:")
with right, st.container(border=True):
    st.markdown("**Tratamento**")
    operations = len(get_operations())
    st.markdown(
        f"Operações aplicadas: {operations} (máximo de {MAX_OPERATIONS})  \n"
        "A base original fica preservada; desfazer volta ao estado anterior exato."
    )
    st.page_link(
        "views/tratamento.py", label="Abrir o Tratamento", icon=":material/cleaning_services:"
    )

st.subheader("Valores ausentes")
tokens = ", ".join(f"`{t}`" for t in DEFAULT_MISSING_TOKENS)
st.markdown(
    f"Na importação, células vazias, células só com espaços e os textos {tokens} são lidos "
    "como ausentes (sem diferenciar maiúsculas e minúsculas). A lista pode ser ajustada a "
    "cada importação. Valores como 0, 999 ou -1 nunca são tratados como ausentes "
    "automaticamente: para isso, use a operação de tratamento correspondente."
)
found = {t: n for t, n in (dataset.missing_by_token if dataset else {}).items() if n > 0}
if found:
    listed = ", ".join(f"`{token}` ({fmt_int(count)})" for token, count in found.items())
    st.caption(f"Na base atual foram encontrados: {listed}.")

st.subheader("Limites da aplicação")
limits = DEFAULT_LIMITS
st.markdown(
    f"- Arquivo: até {limits.max_file_bytes // MEGABYTE} MB (CSV ou XLSX)\n"
    f"- Registros: até {fmt_int(limits.max_rows)}; colunas: até {fmt_int(limits.max_columns)}\n"
    f"- Conteúdo descompactado de um XLSX: até {limits.max_uncompressed_bytes // MEGABYTE} MB\n"
    f"- Um tipo é sugerido quando ao menos {CONFORMITY_THRESHOLD:.0%} dos valores são "
    "compatíveis com ele"
)

st.subheader("Privacidade")
st.markdown(
    "A base enviada fica apenas na memória desta sessão do navegador: não é gravada em disco, "
    "não é enviada a outros serviços e não aparece nos registros (logs) da aplicação. "
    "Fechar a aba ou limpar a sessão descarta tudo. Todos os cálculos são determinísticos e "
    "feitos em Python, sem modelos de linguagem."
)
st.warning(
    "Mesmo assim, evite enviar dados pessoais reais a uma aplicação pública de demonstração.",
    icon=":material/shield:",
)

st.subheader("Limpar a sessão")
st.caption("Remove a base, o esquema, as regras, o tratamento e os parâmetros ajustados.")
if st.button("Limpar a sessão", icon=":material/delete:", key="clear_session"):
    st.session_state.clear()
    st.toast("Sessão limpa.", icon=":material/check:")
    st.rerun()

st.subheader("Sobre")
python = f"{sys.version_info.major}.{sys.version_info.minor}"
st.markdown(
    f"AlexWeb Data Quality, versão {__version__} (Python {python}). Projeto de portfólio da "
    "AlexWeb, com código aberto.\n\n"
    f"- [Manual de uso]({REPO}/blob/main/docs/manual.md)\n"
    f"- [Metodologia de cada cálculo]({REPO}/tree/main/docs/metodologia)\n"
    f"- [Código-fonte]({REPO})"
)
