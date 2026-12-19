"""Páginas Data Quality e Dashboard com as bases de exemplo."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

from alexweb_core.datasets import SAMPLE_DATASETS  # noqa: E402
from alexweb_core.ingestion import load_file  # noqa: E402
from alexweb_core.quality import QualityConfig  # noqa: E402

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"


def open_page(page: str, sample: str = "vendas_ficticias.csv") -> AppTest:
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    app.session_state["dataset"] = load_file(sample, SAMPLE_DATASETS[sample][1]())
    app.switch_page(page).run()
    assert not app.exception, app.exception
    return app


def metric(app: AppTest, label: str) -> str:
    return next(m for m in app.metric if m.label == label).value


@pytest.mark.parametrize("sample", list(SAMPLE_DATASETS))
def test_quality_page_renders(sample):
    app = open_page("views/qualidade.py", sample)
    assert metric(app, "Data Quality Score") not in ("—", "não calculável")


def test_quality_page_sales_numbers():
    app = open_page("views/qualidade.py")
    assert metric(app, "Unicidade") == "99,0%"  # 3 repetições em 303 registros
    assert metric(app, "Data Quality Score") == "97,8"


def test_quality_config_with_key_changes_alerts():
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    sample = "vendas_ficticias.csv"
    app.session_state["dataset"] = load_file(sample, SAMPLE_DATASETS[sample][1]())
    app.session_state["quality_config"] = QualityConfig(
        key_columns=("id_pedido",), optional_columns=("observacao",)
    )
    app.switch_page("views/qualidade.py").run()
    assert not app.exception, app.exception
    assert any("repetições da chave" in w.value for w in app.warning)


def test_dashboard_with_dataset():
    app = open_page("views/dashboard.py")
    assert metric(app, "Registros") == "303"
    assert metric(app, "Registros duplicados") == "3"


def test_configuration_form_applies_key():
    app = open_page("views/qualidade.py")
    key = next(m for m in app.multiselect if m.label == "Chave do registro")
    key.set_value(["id_pedido"])
    next(b for b in app.button if b.label == "Aplicar").click().run()
    assert not app.exception, app.exception
    assert app.session_state["quality_config"].key_columns == ("id_pedido",)
    assert any("repetições da chave" in w.value for w in app.warning)
