"""Página Configurações: resumo dos parâmetros, limites e limpeza da sessão."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

from alexweb_core.datasets import SAMPLE_DATASETS  # noqa: E402
from alexweb_core.ingestion import load_file  # noqa: E402
from alexweb_core.quality import QualityConfig  # noqa: E402
from alexweb_core.stats import OutlierMethod  # noqa: E402
from alexweb_core.treatment import RemoveDuplicates  # noqa: E402

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"
PAGE = "views/configuracoes.py"
SAMPLE = "vendas_ficticias.csv"


def text(app: AppTest) -> str:
    return " ".join(m.value for m in app.markdown)


def test_defaults_without_dataset():
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    app.switch_page(PAGE).run()
    assert not app.exception, app.exception
    assert any("Nenhuma base" in i.value for i in app.info)
    content = text(app)
    assert "Completude: peso 1" in content
    assert "Regra do IQR (cercas de Tukey): 1,5" in content
    assert "Escore z robusto (MAD): 3,5" in content
    assert "até 25 MB" in content and "200.000" in content
    assert "`N/A`" in content


def test_summary_reflects_session_and_clear_resets_it():
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    app.session_state["dataset"] = load_file(SAMPLE, SAMPLE_DATASETS[SAMPLE][1]())
    app.session_state["quality_config"] = QualityConfig(
        key_columns=("id_pedido",), weights={"validade": 2.0}
    )
    app.session_state["outlier_thresholds"] = {OutlierMethod.IQR: 3.0}
    app.session_state["treatment_operations"] = (RemoveDuplicates(),)
    app.switch_page(PAGE).run()
    assert not app.exception, app.exception
    content = text(app)
    assert "Validade: peso 2" in content
    assert "Chave para duplicidade: id_pedido" in content
    assert "Regra do IQR (cercas de Tukey): 3" in content
    assert "Operações aplicadas: 1" in content

    app.button(key="clear_session").click().run()
    assert not app.exception, app.exception
    assert "dataset" not in app.session_state
    assert any("Nenhuma base" in i.value for i in app.info)
    assert "Operações aplicadas: 0" in text(app)
