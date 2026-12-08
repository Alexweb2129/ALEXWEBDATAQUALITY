"""Ponto de entrada da aplicação AlexWeb Data Quality.

Execute a partir da raiz do repositório:

    streamlit run app/main.py

A interface apenas coleta as escolhas do usuário, chama o núcleo analítico
(alexweb_core) e apresenta os resultados. Nenhum cálculo é feito aqui.
Cada página fica em app/views/<chave>.py e é descrita em ui/registry.py.
"""

import sys
from pathlib import Path

# Na publicação (requirements.txt) o núcleo não é instalado como pacote: ele é lido
# diretamente de src/. Localmente, com `pip install -e .`, este trecho não tem efeito.
_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import streamlit as st  # noqa: E402

from ui.layout import ASSETS_DIR, apply_style, sidebar_brand, sidebar_footer  # noqa: E402
from ui.registry import PAGES  # noqa: E402


def build_navigation() -> dict[str, list[st.Page]]:
    """Monta o menu lateral agrupado por seções, na ordem do registro."""
    sections: dict[str, list[st.Page]] = {}
    for page in PAGES:
        sections.setdefault(page.section, []).append(
            st.Page(
                f"views/{page.key}.py",
                title=page.title,
                icon=page.icon,
                url_path=page.key,
                default=page.key == "dashboard",
            )
        )
    return sections


st.set_page_config(
    page_title="AlexWeb Data Quality",
    page_icon=str(ASSETS_DIR / "icon.svg"),
    layout="wide",
)
apply_style()
sidebar_brand()
navigation = st.navigation(build_navigation(), position="sidebar")
sidebar_footer()
navigation.run()
