"""Páginas de estatística com as bases de exemplo: renderização sem erros."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

from alexweb_core.datasets import SAMPLE_DATASETS  # noqa: E402
from alexweb_core.ingestion import load_file  # noqa: E402

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"


def open_page(page: str, sample: str = "vendas_ficticias.csv") -> AppTest:
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    app.session_state["dataset"] = load_file(sample, SAMPLE_DATASETS[sample][1]())
    app.switch_page(page).run()
    assert not app.exception, app.exception
    return app


@pytest.mark.parametrize("sample", list(SAMPLE_DATASETS))
def test_statistics_page_renders(sample):
    app = open_page("views/estatistica.py", sample)
    overview = app.dataframe[0].value
    assert "Média" in overview.columns
    assert any("não foi confirmado" in w.value for w in app.warning)


def test_anscombe_means_in_overview():
    app = open_page("views/estatistica.py", "quarteto_de_anscombe.csv")
    overview = app.dataframe[0].value.set_index("Variável")
    assert overview.loc["x1", "Média"] == "9"
    assert overview.loc["x1", "n válido"] == "11"


def test_explorer_profile_every_column():
    app = open_page("views/explorer.py")
    select = next(s for s in app.selectbox if s.label == "Coluna")
    for name in select.options:
        select.set_value(name).run()
        assert not app.exception, (name, app.exception)
        select = next(s for s in app.selectbox if s.label == "Coluna")


def test_import_page_opens_sample():
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    app.switch_page("views/importacao.py").run()
    next(b for b in app.button if b.label == "Abrir exemplo").click().run()
    assert not app.exception, app.exception
    next(b for b in app.button if b.label == "Usar esta base nas análises").click().run()
    assert app.session_state["dataset"].file_name == "vendas_ficticias.csv"
