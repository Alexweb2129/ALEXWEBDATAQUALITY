"""Componentes visuais reutilizados pelas páginas da aplicação."""

import sys
from pathlib import Path

import streamlit as st

from alexweb_core import __version__
from ui.registry import ROADMAP, PageSpec
from ui.state import get_dataset, get_operations, is_schema_confirmed

ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"

_CSS = """
<style>
.aw-eyebrow {
    color: #FFC727; font-size: .75rem; font-weight: 600;
    letter-spacing: .12em; text-transform: uppercase;
}
.aw-muted { color: #9CA0A8; }
</style>
"""


def apply_style() -> None:
    """Aplica os ajustes visuais que o tema nativo do Streamlit não cobre."""
    st.html(_CSS)


def sidebar_brand() -> None:
    """Exibe a marca da aplicação no topo do menu lateral."""
    st.logo(
        str(ASSETS_DIR / "logo.svg"),
        size="large",
        link="https://alexweb.com.br/",
        icon_image=str(ASSETS_DIR / "icon.svg"),
    )


def sidebar_footer() -> None:
    """Exibe a base ativa e a versão da aplicação no fim do menu lateral."""
    dataset = get_dataset()
    with st.sidebar:
        if dataset is not None:
            rows = f"{dataset.n_rows:,}".replace(",", ".")
            st.caption(
                f":material/dataset: **{dataset.file_name}**  \n"
                f"{rows} registros · {dataset.n_columns} colunas"
            )
            operations = len(get_operations())
            if operations:
                plural = "operação" if operations == 1 else "operações"
                st.caption(f":material/cleaning_services: Base tratada · {operations} {plural}")
            if is_schema_confirmed():
                st.caption(":material/verified: Esquema confirmado")
            else:
                st.caption(":material/pending: Esquema não confirmado")
        else:
            st.caption(":material/dataset: Nenhuma base carregada")
        python = f"{sys.version_info.major}.{sys.version_info.minor}"
        st.caption(f"Versão {__version__} · Python {python} · em desenvolvimento")


def page_header(page: PageSpec) -> None:
    """Cabeçalho padrão das páginas."""
    st.html(f'<div class="aw-eyebrow">{page.section}</div>')
    st.title(page.title)
    st.markdown(f'<p class="aw-muted">{page.description}</p>', unsafe_allow_html=True)


def planned_page(page: PageSpec) -> None:
    """Conteúdo provisório de uma página que ainda será implementada."""
    page_header(page)
    with st.container(border=True):
        st.markdown(f"**Em desenvolvimento** · prevista para a versão **{page.planned_version}**")
        st.markdown("\n".join(f"- {item}" for item in page.planned_features))


def roadmap() -> None:
    """Exibe o roteiro de versões do projeto."""
    st.subheader("Roteiro de desenvolvimento")
    for milestone in ROADMAP:
        status = ":green[Concluída]" if milestone.done else ":gray[Planejada]"
        with st.container(border=True):
            left, right = st.columns([4, 1])
            left.markdown(f"**{milestone.version} · {milestone.title}**  \n{milestone.summary}")
            right.markdown(status)
