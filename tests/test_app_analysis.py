"""Páginas Outliers e Correlações com as bases de exemplo."""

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


def test_pages_without_dataset():
    for page in ("views/outliers.py", "views/correlacoes.py"):
        app = AppTest.from_file(str(MAIN), default_timeout=60).run()
        app.switch_page(page).run()
        assert not app.exception
        assert any("Nenhuma base" in i.value for i in app.info)


@pytest.mark.parametrize("sample", list(SAMPLE_DATASETS))
def test_outliers_every_column_and_method(sample):
    app = open_page("views/outliers.py", sample)
    overview = app.dataframe[0].value
    assert "n válido" in overview.columns
    column = next(s for s in app.selectbox if s.label == "Variável")
    for name in column.options:
        column.set_value(name).run()
        for option in app.radio(key="outlier_method").options:
            app.radio(key="outlier_method").set_value(option).run()
            assert not app.exception, (name, option, app.exception)
        column = next(s for s in app.selectbox if s.label == "Variável")


def test_outliers_finds_planted_extremes():
    # a base de vendas tem 2 valores extremos plantados (zeros a mais) em valor_total
    app = open_page("views/outliers.py")
    app.selectbox(key="outlier_column").set_value("valor_total").run()
    listing = app.dataframe[1].value
    assert listing["valor_total"].iloc[:2].tolist() == ["480.000", "250.000"]
    assert set(listing["Posição"].iloc[:2]) == {"acima"}


def test_anscombe_robust_not_applicable():
    # n = 11 em cada coluna: o z-score se aplica (n > 10), mas o MAD de x4 é zero
    app = open_page("views/outliers.py", "quarteto_de_anscombe.csv")
    overview = app.dataframe[0].value.set_index("Variável")
    robust = next(c for c in overview.columns if c.startswith("Z-score robusto"))
    assert overview.loc["x4", robust] == "—"


def test_thresholds_form():
    app = open_page("views/outliers.py")
    app.number_input(key="threshold_iqr").set_value(3.0)
    next(b for b in app.button if b.label == "Aplicar limiares").click().run()
    assert not app.exception
    assert any(c.endswith("(3)") for c in app.dataframe[0].value.columns)
    assert any(c.endswith("(3,5)") for c in app.dataframe[0].value.columns)


@pytest.mark.parametrize("sample", list(SAMPLE_DATASETS))
def test_correlation_page_renders(sample):
    app = open_page("views/correlacoes.py", sample)
    assert any("não implica causalidade" in w.value for w in app.warning)
    app.radio(key="correlation_method").set_value(app.radio(key="correlation_method").options[1])
    app.run()
    assert not app.exception


def test_anscombe_pearson_in_scatter():
    app = open_page("views/correlacoes.py", "quarteto_de_anscombe.csv")
    for i in range(1, 5):
        app.selectbox(key="scatter_x").set_value(f"x{i}").run()
        app.selectbox(key="scatter_y").set_value(f"y{i}").run()
        metrics = {m.label: m.value for m in app.metric}
        assert metrics["Pearson"] in ("0,816", "0,817"), (i, metrics)
        assert metrics["n do par"] == "11"
