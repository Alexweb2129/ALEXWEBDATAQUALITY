"""Página Tratamento de Dados: pré-visualização, confirmação, desfazer e integração."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

from alexweb_core.datasets import SALES_ISSUES, SAMPLE_DATASETS  # noqa: E402
from alexweb_core.ingestion import load_file  # noqa: E402
from alexweb_core.treatment import (  # noqa: E402
    ImputationMethod,
    Impute,
    RemoveDuplicates,
    UnifyVariants,
)

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"
SAMPLE = "vendas_ficticias.csv"


def open_page(page: str = "views/tratamento.py", operations=()) -> AppTest:
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    app.session_state["dataset"] = load_file(SAMPLE, SAMPLE_DATASETS[SAMPLE][1]())
    if operations:
        app.session_state["treatment_operations"] = tuple(operations)
    app.switch_page(page).run()
    assert not app.exception, app.exception
    return app


def button(app: AppTest, label: str):
    return next(b for b in app.button if b.label == label)


def metric(app: AppTest, label: str) -> str:
    return next(m.value for m in app.metric if m.label == label)


def test_page_without_dataset():
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    app.switch_page("views/tratamento.py").run()
    assert not app.exception
    assert any("Nenhuma base" in i.value for i in app.info)


def test_preview_then_confirm_then_undo():
    app = open_page()
    # padrão: remover duplicados (sem chave)
    assert metric(app, "Registros removidos") == str(SALES_ISSUES["registros_duplicados"])
    assert app.session_state["dataset"].n_rows == 303  # nada aplicado sem confirmação
    button(app, "Confirmar e aplicar").click().run()
    assert not app.exception
    assert len(app.session_state["treatment_operations"]) == 1
    assert metric(app, "Registros") == "300"
    assert app.session_state["dataset"].n_rows == 303  # a original continua intacta
    button(app, "Desfazer a última operação").click().run()
    assert not app.exception
    assert app.session_state["treatment_operations"] == ()
    assert metric(app, "Registros") == "303"


@pytest.mark.parametrize("choice", ["duplicados", "remover", "imputar", "nao_conformes",
                                    "espacos", "variantes", "caixa", "substituir", "datas"])  # fmt: skip
def test_every_operation_previews(choice):
    app = open_page()
    app.selectbox(key="treat_operation").set_value(choice).run()
    assert not app.exception, (choice, app.exception)


def test_imputation_counts_and_compare_tab():
    ops = [Impute("satisfacao", ImputationMethod.MODE, "bom")]
    app = open_page(operations=ops)
    assert metric(app, "Células imputadas") == str(SALES_ISSUES["ausentes_satisfacao"])
    tables = [d.value for d in app.dataframe]
    compare = next(t for t in tables if "Original" in t.columns and "Medida" in t.columns)
    row = compare.set_index("Medida").loc["Células imputadas"]
    assert row["Tratada"] == "15"


def test_other_pages_use_treated_data():
    ops = [RemoveDuplicates(), UnifyVariants("canal")]
    for page in ("views/dashboard.py", "views/qualidade.py", "views/estatistica.py",
                 "views/explorer.py", "views/validacao.py", "views/outliers.py",
                 "views/correlacoes.py"):  # fmt: skip
        app = open_page(page, ops)
        assert not app.exception, (page, app.exception)
    app = open_page("views/qualidade.py", ops)
    assert any("Base tratada" in c.value for c in app.caption)
