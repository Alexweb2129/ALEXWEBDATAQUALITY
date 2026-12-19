"""Bases de exemplo: Anscombe (valores publicados) e vendas fictícias (problemas conhecidos)."""

import pandas as pd
import pytest

from alexweb_core.datasets import (
    SALES_ISSUES,
    SALES_ROWS,
    SAMPLE_DATASETS,
    anscombe_quartet,
    sales_csv,
    sales_records,
)
from alexweb_core.ingestion import load_file
from alexweb_core.schema import StatKind, convert, infer_schema
from alexweb_core.stats import compare_methods, describe_numeric, pair_stats


def test_anscombe_same_summary_statistics():
    # Anscombe (1973): em todos os grupos, média de x = 9 e variância amostral de x = 11
    # (exatos); média de y ≈ 7,50 e variância de y ≈ 4,12.
    data = anscombe_quartet()
    for i in range(1, 5):
        x, y = describe_numeric(data[f"x{i}"]), describe_numeric(data[f"y{i}"])
        assert x.mean.value == 9
        assert x.variance.value == pytest.approx(11)
        assert y.mean.value == pytest.approx(7.50, abs=0.01)
        assert y.variance.value == pytest.approx(4.12, abs=0.01)


def test_anscombe_csv_is_inferred_as_quantitative():
    _, factory = SAMPLE_DATASETS["quarteto_de_anscombe.csv"]
    schema = infer_schema(load_file("quarteto_de_anscombe.csv", factory()).data)
    for i in range(1, 5):
        assert schema[f"x{i}"].stat_kind is StatKind.DISCRETE
        assert schema[f"y{i}"].stat_kind is StatKind.CONTINUOUS


def test_sales_records_are_deterministic():
    assert sales_records() == sales_records()
    assert sales_records(seed=1) != sales_records()


def test_sales_known_issues():
    _, factory = SAMPLE_DATASETS["vendas_ficticias.csv"]
    data = load_file("vendas_ficticias.csv", factory()).data
    assert len(data) == SALES_ROWS + SALES_ISSUES["registros_duplicados"]
    assert int(data.duplicated().sum()) == SALES_ISSUES["registros_duplicados"]

    schema = infer_schema(data)
    typed = convert(data, schema)
    assert int(typed.nonconforming["data_pedido"].sum()) == 1  # 31/02/2024
    assert (typed.data["quantidade"] < 0).sum() == 1
    assert (typed.data["valor_total"] >= 250_000).sum() == 2
    # Linhas duplicadas podem repetir um ausente; contamos só nos registros originais.
    original = data.iloc[:SALES_ROWS]
    assert int(original["uf"].isna().sum()) == SALES_ISSUES["ausentes_uf"]
    assert int(original["satisfacao"].isna().sum()) == SALES_ISSUES["ausentes_satisfacao"]


def test_sales_schema():
    _, factory = SAMPLE_DATASETS["vendas_ficticias.csv"]
    schema = infer_schema(load_file("vendas_ficticias.csv", factory()).data)
    assert schema["id_pedido"].stat_kind is StatKind.IDENTIFIER
    assert schema["cliente_cpf"].stat_kind is StatKind.IDENTIFIER
    assert schema["quantidade"].stat_kind is StatKind.DISCRETE
    assert schema["valor_total"].stat_kind is StatKind.CONTINUOUS
    assert schema["pago"].stat_kind is StatKind.BINARY
    assert schema["data_pedido"].stat_kind is StatKind.TEMPORAL
    assert isinstance(load_file("v.csv", factory()).data, pd.DataFrame)


def test_quality_finds_exactly_the_planted_issues():
    from alexweb_core.quality import DATE_FORMAT, VARIANT, WHITESPACE, assess_quality

    _, factory = SAMPLE_DATASETS["vendas_ficticias.csv"]
    data = load_file("vendas_ficticias.csv", factory()).data
    schema = infer_schema(data)
    report = assess_quality(data, schema, convert(data, schema))
    assert report.dimensions["unicidade"].affected == SALES_ISSUES["registros_duplicados"]
    assert report.dimensions["validade"].affected == SALES_ISSUES["data_inexistente"]
    counts = report.consistency.counts.set_index(["coluna", "verificacao"])["celulas"]
    assert counts["canal", VARIANT] == SALES_ISSUES["variantes_de_caixa"]
    assert counts["uf", WHITESPACE] == SALES_ISSUES["espacos_extras"]
    assert counts["data_pedido", DATE_FORMAT] == SALES_ISSUES["data_em_outro_formato"]
    assert report.dimensions["consistencia"].affected == 9
    missing = report.missing.by_column.set_index("coluna")["ausentes"]
    assert missing["uf"] == SALES_ISSUES["ausentes_uf"]
    assert missing["satisfacao"] == SALES_ISSUES["ausentes_satisfacao"]


def test_rules_find_exactly_the_planted_issues():
    from datetime import date

    from alexweb_core.validation import Rule, RuleKind, evaluate_rules

    _, factory = SAMPLE_DATASETS["vendas_ficticias.csv"]
    data = load_file("vendas_ficticias.csv", factory()).data
    schema = infer_schema(data)
    typed = convert(data, schema)
    rules = [Rule(RuleKind.CPF, "cliente_cpf"), Rule(RuleKind.NON_NEGATIVE, "quantidade")]
    cpf, quantity = evaluate_rules(rules, data, typed, schema, date(2026, 12, 19))
    assert cpf.count == SALES_ISSUES["cpf_invalido"]
    assert quantity.count == SALES_ISSUES["quantidade_negativa"]


def test_outlier_methods_flag_the_planted_extremes():
    # os 2 valores extremos (250.000 e 480.000) são sinalizados pelos três métodos
    data = load_file("vendas.csv", sales_csv()).data
    schema = infer_schema(data)
    values = convert(data, schema).data["valor_total"]
    for result in compare_methods(values):
        assert result.applicable, result.method
        assert {250_000.0, 480_000.0} <= set(result.flagged), result.method


def test_extremes_hide_pearson_but_not_spearman():
    # valor_total = quantidade × preço, mas os 2 extremos plantados dominam as somas de
    # Pearson (r ≈ 0); Spearman, por postos, mostra a associação (ρ > 0,7)
    data = load_file("vendas.csv", sales_csv()).data
    typed = convert(data, infer_schema(data)).data
    pair = pair_stats(typed["preco_unitario"], typed["valor_total"])
    assert abs(pair.pearson.value) < 0.05
    assert pair.spearman.value > 0.7
