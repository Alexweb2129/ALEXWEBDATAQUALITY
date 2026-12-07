"""Página Data Explorer com uma base carregada: revisão, alteração e confirmação do esquema."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

from alexweb_core.ingestion import load_file  # noqa: E402
from alexweb_core.schema import DataKind, DateOrder, StatKind  # noqa: E402

APP_DIR = Path(__file__).resolve().parents[1] / "app"
MAIN = APP_DIR / "main.py"
FIXTURES = Path(__file__).parent / "fixtures"


def open_explorer(csv_text: str | None = None) -> AppTest:
    if csv_text is None:
        path = FIXTURES / "esquema" / "vendas.csv"
        dataset = load_file(path.name, path.read_bytes())
    else:
        dataset = load_file("teste.csv", csv_text.encode())
    app = AppTest.from_file(str(MAIN), default_timeout=30).run()
    app.session_state["dataset"] = dataset
    app.switch_page("views/explorer.py").run()
    assert not app.exception, app.exception
    return app


def test_explorer_without_dataset_points_to_import():
    app = AppTest.from_file(str(MAIN), default_timeout=30).run()
    app.switch_page("views/explorer.py").run()
    assert not app.exception
    assert "Nenhuma base carregada" in app.info[0].value


def test_explorer_infers_and_confirms_schema():
    app = open_explorer()
    schema = app.session_state["schema"]
    assert schema["cliente_cpf"].stat_kind is StatKind.IDENTIFIER
    assert not schema.confirmed
    confirm = next(b for b in app.button if b.label == "Confirmar esquema")
    confirm.click().run()
    assert not app.exception
    assert app.session_state["schema"].confirmed
    assert any("Esquema confirmado" in c.value for c in app.sidebar.caption)


def test_ambiguous_dates_block_confirmation_until_answered():
    app = open_explorer("quando;valor\n03/04/2024;1\n05/06/2024;2\n")
    schema = app.session_state["schema"]
    assert schema.ambiguous_columns == ["quando"]
    confirm = next(b for b in app.button if b.label == "Confirmar esquema")
    assert confirm.disabled

    app.radio[0].set_value(DateOrder.MDY).run()
    next(b for b in app.button if b.label == "Confirmar interpretação").click().run()
    assert not app.exception
    column = app.session_state["schema"]["quando"]
    assert (column.date_order, column.ambiguous, column.user_defined) == (
        DateOrder.MDY,
        False,
        True,
    )
    assert not next(b for b in app.button if b.label == "Confirmar esquema").disabled


def test_restore_discards_user_changes():
    from alexweb_core.schema import DatasetSchema, evaluate_column

    app = open_explorer()
    data = app.session_state["dataset"].data
    schema = app.session_state["schema"]
    columns = dict(schema.columns)
    columns["data_pedido"] = evaluate_column(data["data_pedido"], "data_pedido", DataKind.DATE)
    app.session_state["schema"] = DatasetSchema(columns)
    app.run()
    assert app.session_state["schema"]["data_pedido"].kind is DataKind.DATE
    next(b for b in app.button if b.label == "Restaurar sugestão automática").click().run()
    assert not app.exception
    assert app.session_state["schema"]["data_pedido"].kind is DataKind.TEXT


def _schema_view():
    import sys

    sys.path.insert(0, str(APP_DIR))
    try:
        from ui import schema_view
    finally:
        sys.path.remove(str(APP_DIR))
    return schema_view


def test_table_edits_propagate_to_schema():
    from alexweb_core.schema import infer_schema

    view = _schema_view()
    path = FIXTURES / "esquema" / "vendas.csv"
    data = load_file(path.name, path.read_bytes()).data
    schema = infer_schema(data)
    before = view._schema_table(schema)
    assert view._apply_edits(data, schema, before, before.copy()) is None

    after = before.copy()
    row = after.index[after["Coluna"] == "data_pedido"][0]
    after.loc[row, "Tipo"] = str(DataKind.DATE)
    sat = after.index[after["Coluna"] == "satisfacao"][0]
    after.loc[sat, "Natureza"] = str(StatKind.ORDINAL)
    updated = view._apply_edits(data, schema, before, after)

    date = updated["data_pedido"]
    assert (date.kind, date.stat_kind, date.date_order) == (
        DataKind.DATE,
        StatKind.TEMPORAL,
        DateOrder.DMY,
    )
    assert (date.n_conforming, date.nonconforming_examples) == (11, ("31/02/2024",))
    assert updated["satisfacao"].stat_kind is StatKind.ORDINAL
    assert updated["uf"] == schema["uf"]  # colunas não alteradas permanecem iguais
    assert not updated.confirmed  # qualquer alteração exige nova confirmação
