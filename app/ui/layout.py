"""Componentes visuais reutilizados pelas páginas da aplicação."""

from pathlib import Path

import streamlit as st

from alexweb_core import __version__
from ui.registry import ROADMAP, PageSpec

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
    """Exibe a versão da aplicação no fim do menu lateral."""
    with st.sidebar:
        st.caption(f"Versão {__version__} · em desenvolvimento")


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
