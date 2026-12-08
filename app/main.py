"""Ponto de entrada da aplicação AlexWeb Data Quality.

Execute a partir da raiz do repositório:

    streamlit run app/main.py

A interface apenas coleta as escolhas do usuário, chama o núcleo analítico
(alexweb_core) e apresenta os resultados. Nenhum cálculo é feito aqui.
Cada página fica em app/views/<chave>.py e é descrita em ui/registry.py.
"""

import os
import sys
from pathlib import Path

# Na publicação (requirements.txt) o núcleo não é instalado como pacote: ele é lido
# diretamente de src/.
_SRC = str(Path(__file__).resolve().parents[1] / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

# O Streamlit só recarrega, quando os arquivos mudam, os módulos da pasta app/ e os das
# pastas listadas em PYTHONPATH. Sem esta linha, uma atualização do repositório no
# servidor recarregaria a interface, mas manteria o núcleo antigo na memória, e as duas
# versões se misturariam (ver decisão 0007).
_pythonpath = os.environ.get("PYTHONPATH", "")
if _SRC not in _pythonpath.split(os.pathsep):
    os.environ["PYTHONPATH"] = os.pathsep.join(p for p in (_SRC, _pythonpath) if p)

import streamlit as st  # noqa: E402

import alexweb_core  # noqa: E402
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

# Quando o núcleo é recarregado, os objetos guardados na sessão (base importada,
# esquema) pertencem à versão anterior das classes e não podem ser reaproveitados.
_core_id = id(alexweb_core)
if st.session_state.get("_core_module_id", _core_id) != _core_id:
    st.session_state.clear()
    st.toast(
        "O aplicativo foi atualizado. Importe a base novamente para continuar.",
        icon=":material/update:",
    )
st.session_state["_core_module_id"] = _core_id

apply_style()
sidebar_brand()
navigation = st.navigation(build_navigation(), position="sidebar")
sidebar_footer()
navigation.run()
