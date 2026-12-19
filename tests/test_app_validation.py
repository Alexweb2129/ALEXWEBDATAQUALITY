"""Página Validação de Dados: sugestões, criação, remoção e integração com o DQS."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

from alexweb_core.datasets import SAMPLE_DATASETS  # noqa: E402
from alexweb_core.ingestion import load_file  # noqa: E402
from alexweb_core.validation import Rule, RuleKind  # noqa: E402

MAIN = Path(__file__).resolve().parents[1] / "app" / "main.py"


def open_page(page: str = "views/validacao.py", rules=()) -> AppTest:
    app = AppTest.from_file(str(MAIN), default_timeout=60).run()
    sample = "vendas_ficticias.csv"
    app.session_state["dataset"] = load_file(sample, SAMPLE_DATASETS[sample][1]())
    if rules:
        app.session_state["validation_rules"] = tuple(rules)
    app.switch_page(page).run()
    assert not app.exception, app.exception
    return app


def button(app: AppTest, label: str):
    return next(b for b in app.button if b.label == label)


def test_adopt_suggestions():
    app = open_page()
    assert "não confirma que existam" in app.info[0].value
    button(app, "Adotar as regras escolhidas").click().run()
    assert not app.exception, app.exception
    rules = app.session_state["validation_rules"]
    assert any(r.kind is RuleKind.CPF for r in rules)
    occurrences = next(m for m in app.metric if m.label == "Ocorrências").value
    assert occurrences == "3"  # 2 CPFs com verificador errado + 1 quantidade negativa


def test_create_rule_through_form():
    app = open_page()
    app.selectbox(key="rule_column").set_value("quantidade").run()
    app.selectbox(key="rule_kind").set_value(RuleKind.RANGE).run()
    app.number_input[0].set_value(1).run()
    app.number_input[1].set_value(10).run()
    button(app, "Adicionar regra").click().run()
    assert not app.exception, app.exception
    (rule,) = app.session_state["validation_rules"]
    assert (rule.kind, rule.minimum, rule.maximum) == (RuleKind.RANGE, 1, 10)


def test_invalid_rule_shows_error():
    app = open_page()
    app.selectbox(key="rule_column").set_value("quantidade").run()
    app.selectbox(key="rule_kind").set_value(RuleKind.RANGE).run()
    button(app, "Adicionar regra").click().run()
    assert any("ao menos um limite" in e.value for e in app.error)
    assert "validation_rules" not in app.session_state


def test_rules_feed_the_quality_score():
    rules = (Rule(RuleKind.NON_NEGATIVE, "quantidade"),)
    app = open_page("views/qualidade.py", rules)
    assert any("regras do usuário: 1" in c.value for c in app.caption)
    report = app.session_state["_quality_cache"][1]
    assert report.dimensions["validade"].affected == 2  # data inexistente + quantidade −2


def test_remove_all_rules():
    app = open_page(rules=(Rule(RuleKind.CPF, "cliente_cpf"),))
    button(app, "Remover todas").click().run()
    assert app.session_state["validation_rules"] == ()
