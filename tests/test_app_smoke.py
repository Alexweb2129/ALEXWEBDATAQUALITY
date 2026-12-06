"""Teste de fumaça da interface: a aplicação abre e todas as páginas renderizam sem erro."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

APP_DIR = Path(__file__).resolve().parents[1] / "app"
MAIN = APP_DIR / "main.py"


def _page_keys() -> list[str]:
    import sys

    sys.path.insert(0, str(APP_DIR))
    try:
        from ui.registry import PAGES
    finally:
        sys.path.remove(str(APP_DIR))
    return [page.key for page in PAGES]


def test_app_starts_on_dashboard():
    app = AppTest.from_file(str(MAIN), default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == "Dashboard"


@pytest.mark.parametrize("key", _page_keys())
def test_every_page_renders(key):
    app = AppTest.from_file(str(MAIN), default_timeout=30).run()
    app.switch_page(f"views/{key}.py").run()
    assert not app.exception
    assert app.title, f"A página {key!r} não exibiu título"


def test_pasta_pages_reservada_nao_e_usada():
    """Uma pasta app/pages ativaria a navegação antiga do Streamlit no primeiro acesso."""
    assert not (APP_DIR / "pages").exists()
