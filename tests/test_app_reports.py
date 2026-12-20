"""Página Relatórios e carga de histórico na página Tratamento."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

from alexweb_core.datasets import SAMPLE_DATASETS  # noqa: E402
from alexweb_core.export import ExportFormat  # noqa: E402
from alexweb_core.ingestion import load_file  # noqa: E402
from alexweb_core.treatment import RemoveDuplicates, UnifyVariants  # noqa: E402

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"
SAMPLE = "vendas_ficticias.csv"


def open_page(page: str = "views/relatorios.py", operations=()) -> AppTest:
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    app.session_state["dataset"] = load_file(SAMPLE, SAMPLE_DATASETS[SAMPLE][1]())
    if operations:
        app.session_state["treatment_operations"] = tuple(operations)
    app.switch_page(page).run()
    assert not app.exception, app.exception
    return app


def captions(app: AppTest) -> str:
    return " ".join(c.value for c in app.caption)


def test_page_without_dataset():
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    app.switch_page("views/relatorios.py").run()
    assert not app.exception
    assert any("Nenhuma base" in i.value for i in app.info)


def test_every_format_without_treatment():
    app = open_page()
    for fmt in ExportFormat:
        app.radio(key="export_format").set_value(fmt).run()
        if fmt is ExportFormat.XLSX:  # gerado sob demanda
            assert "sob demanda" in captions(app)
            app.button(key="build_xlsx").click().run()
        assert not app.exception, (fmt, app.exception)
        assert "303 registros" in captions(app)
    assert "Nenhuma operação aplicada" in captions(app)


def test_treated_base_and_history():
    app = open_page(operations=[RemoveDuplicates(), UnifyVariants("canal")])
    assert app.radio(key="export_which").value == "tratada"
    assert "300 registros" in captions(app)
    assert "2 operações, com" in captions(app)
    app.radio(key="export_which").set_value("original").run()
    assert "303 registros" in captions(app)


def test_unprotected_csv_shows_warning():
    app = open_page()
    app.checkbox(key="export_protect").uncheck().run()
    assert any("Sem a proteção" in w.value for w in app.warning)
