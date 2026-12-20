"""Exportação, histórico em JSON e relatório HTML."""

import json

import pandas as pd
import pytest

from alexweb_core import __version__
from alexweb_core.datasets import SAMPLE_DATASETS, sales_csv
from alexweb_core.export import (
    ExportFormat,
    export_dataset,
    format_decimal,
    looks_like_formula,
    neutralize,
)
from alexweb_core.ingestion import load_file
from alexweb_core.quality import assess_quality
from alexweb_core.reporting import ReportData, build_report
from alexweb_core.schema import NumberFormat, convert, infer_schema
from alexweb_core.stats import outlier_overview, profile_column
from alexweb_core.treatment import (
    HistoryError,
    ImputationMethod,
    RemoveDuplicates,
    TrimSpaces,
    UnifyVariants,
    apply_operations,
    operations_from_json,
    operations_to_json,
    propose_imputation,
)
from alexweb_core.validation import Rule, RuleKind, Severity, evaluate_rules

PREFER = {
    ExportFormat.CSV_BR: NumberFormat.BR,
    ExportFormat.CSV_INTL: NumberFormat.INTL,
    ExportFormat.XLSX: NumberFormat.INTL,
}


def frame(rows, columns):
    return pd.DataFrame(rows, columns=columns, dtype="string")


def export(data, fmt, protect=True):
    schema = infer_schema(data)
    return export_dataset(data, convert(data, schema), schema, fmt, protect, "teste"), schema


# --- Injeção de fórmulas -------------------------------------------------------------------


@pytest.mark.parametrize(
    "text", ["=SOMA(A1:A9)", "+55 11 99999-0000", "-abc", "@usuario", "\tx", "=1+1"]
)
def test_formula_like_texts_are_neutralized(text):
    assert looks_like_formula(text)
    assert neutralize(text) == "'" + text


@pytest.mark.parametrize("text", ["-30", "-1.234,56", "+5", "-2.5", "-1e3", "abc", "", "a=b"])
def test_numbers_and_plain_text_are_untouched(text):
    assert neutralize(text) == text


def test_csv_neutralizes_text_but_not_negative_numbers():
    data = frame([('=HYPERLINK("x")', "-30"), ("@SOMA(1)", "10"), ("ok", "5")], ["nota", "v"])
    result, _ = export(data, ExportFormat.CSV_BR)
    text = result.content.decode("utf-8-sig")
    assert "'=HYPERLINK" in text and "'@SOMA(1)" in text
    assert "\r\n-30" not in text and ";-30\r\n" in text  # o número negativo não muda
    assert (result.neutralized, result.formula_like) == (2, 2)


def test_csv_without_protection_keeps_text_exactly():
    data = frame([("=1+1",)], ["f"])
    result, _ = export(data, ExportFormat.CSV_INTL, protect=False)
    assert result.content.decode().splitlines()[1] == "=1+1"
    assert result.neutralized == 0 and result.formula_like == 1


def test_xlsx_never_writes_formulas_and_keeps_content():
    data = frame([("=1+1", "-30"), ("texto", "7")], ["f", "v"])
    result, _ = export(data, ExportFormat.XLSX)
    back = load_file("teste.xlsx", result.content).data
    assert back["f"].tolist() == ["=1+1", "texto"]  # texto, não o resultado 2
    assert back["v"].tolist() == ["-30", "7"]
    assert result.formula_like == 1 and result.neutralized == 0


# --- Formatos e reimportação ---------------------------------------------------------------


def test_format_decimal():
    assert format_decimal(2065.95, NumberFormat.BR) == "2065,95"
    assert format_decimal(0.1 + 0.2, NumberFormat.INTL) == "0.30000000000000004"
    assert format_decimal(1e20, NumberFormat.INTL) == "100000000000000000000"
    assert format_decimal(-0.5, NumberFormat.BR) == "-0,5"


def test_brazilian_values_become_international():
    data = frame([("1.234,5", "31/12/2024"), ("-2,25", "01/02/2024")], ["valor", "data"])
    result, _ = export(data, ExportFormat.CSV_INTL)
    lines = result.content.decode().splitlines()
    assert lines == ["valor,data", "1234.5,2024-12-31", "-2.25,2024-02-01"]


def test_nonconforming_values_are_kept_as_text():
    data = frame([(str(i),) for i in range(30)] + [("abc",)], ["n"])
    result, schema = export(data, ExportFormat.CSV_BR)
    assert schema["n"].kind.value == "inteiro"
    assert result.kept_as_text == 1
    assert result.content.decode("utf-8-sig").splitlines()[-1] == "abc"


@pytest.mark.parametrize("fmt", list(ExportFormat))
@pytest.mark.parametrize("sample", list(SAMPLE_DATASETS))
def test_reimport_reproduces_the_data(fmt, sample):
    # Critério de aceite da v0.8: reimportar uma exportação reproduz os dados
    original = load_file(sample, SAMPLE_DATASETS[sample][1]()).data
    schema = infer_schema(original)
    typed = convert(original, schema)
    result = export_dataset(original, typed, schema, fmt)
    back = load_file(result.file_name, result.content).data
    back_schema = infer_schema(back, PREFER[fmt])
    back_typed = convert(back, back_schema)
    assert list(back.columns) == list(original.columns)
    assert len(back) == len(original)
    for name in original.columns:
        assert back_schema[name].kind == schema[name].kind, name
        a, b = typed.data[name], back_typed.data[name]
        pd.testing.assert_series_equal(
            a.reset_index(drop=True), b.reset_index(drop=True), check_names=False, check_dtype=False
        )
        # valores não conformes voltam como o mesmo texto
        bad = typed.nonconforming[name]
        assert back[name][bad.to_numpy()].tolist() == original[name][bad].tolist(), name


def test_export_treated_base_keeps_original_record_positions_out():
    data = load_file("vendas.csv", sales_csv()).data
    schema = infer_schema(data)
    treated = apply_operations(data, schema, [RemoveDuplicates()]).data
    result = export_dataset(treated, convert(treated, schema), schema, ExportFormat.CSV_BR)
    assert result.n_rows == 300
    back = load_file("x.csv", result.content).data
    assert len(back) == 300


# --- Histórico em JSON ---------------------------------------------------------------------


EXAMPLE = frame(
    [("1", "São Paulo", "100"), ("2", "são paulo", "250"), ("3", None, "-30"),
     ("3", "Rio", "80"), ("5", "Rio ", None)],
    ["id", "cidade", "valor"],
)  # fmt: skip


def test_history_round_trip_reproduces_treatment():
    schema = infer_schema(EXAMPLE)
    ops = [
        TrimSpaces("cidade"),
        UnifyVariants("cidade"),
        propose_imputation(EXAMPLE, schema, "valor", ImputationMethod.MEDIAN).operation,
        RemoveDuplicates(("id",)),
    ]
    result = apply_operations(EXAMPLE, schema, ops)
    text = operations_to_json(result.steps, "exemplo.csv", __version__)
    payload = json.loads(text)
    assert payload["formato"] == "alexweb-data-quality/tratamento"
    assert payload["operacoes"][2]["parametros"] == {
        "column": "valor", "method": "mediana", "value": "90"
    }  # fmt: skip
    assert payload["operacoes"][3]["efeito"]["registros_removidos"] == 1
    loaded = operations_from_json(text)
    assert loaded == ops
    pd.testing.assert_frame_equal(apply_operations(EXAMPLE, schema, loaded).data, result.data)


@pytest.mark.parametrize(
    "text",
    [
        "não é json",
        "[]",
        '{"formato": "outro", "versao": 1, "operacoes": []}',
        '{"formato": "alexweb-data-quality/tratamento", "versao": 9, "operacoes": []}',
        '{"formato": "alexweb-data-quality/tratamento", "versao": 1, "operacoes": [{"tipo": "x"}]}',
        '{"formato": "alexweb-data-quality/tratamento", "versao": 1, "operacoes": '
        '[{"tipo": "remover_espacos", "parametros": {"column": 3}}]}',
        '{"formato": "alexweb-data-quality/tratamento", "versao": 1, "operacoes": '
        '[{"tipo": "remover_espacos", "parametros": {"coluna": "x"}}]}',
        '{"formato": "alexweb-data-quality/tratamento", "versao": 1, "operacoes": '
        '[{"tipo": "imputar", "parametros": {"column": "x", "method": "chute", "value": "1"}}]}',
        '{"formato": "alexweb-data-quality/tratamento", "versao": 1, "operacoes": '
        '[{"tipo": "remover_espacos", "parametros": {}}]}',
    ],
)
def test_invalid_history_is_refused(text):
    with pytest.raises(HistoryError):
        operations_from_json(text)


# --- Relatório HTML ------------------------------------------------------------------------


def report_for(data, steps=(), rules=()):
    schema = infer_schema(data)
    typed = convert(data, schema)
    results = evaluate_rules(list(rules), data, typed, schema) if rules else []
    quality = assess_quality(data, schema, typed, None, tuple(r.outcome() for r in results))
    profiles = {
        c.name: profile_column(typed.data[c.name], c, int(typed.nonconforming[c.name].sum()))
        for c in schema
    }
    numeric = [n for n, p in profiles.items() if p.numeric is not None]
    return build_report(
        ReportData(
            file_name=data.attrs.get("name", "base.csv"),
            app_version=__version__,
            schema=schema,
            quality=quality,
            profiles=profiles,
            missing_cells=int(data.isna().to_numpy().sum()),
            rule_results=results,
            outliers=outlier_overview(typed.data[numeric]) if numeric else None,
            steps=tuple(steps),
        )
    )


def test_report_is_self_contained_and_escapes_values():
    data = frame(
        [("<script>alert(1)</script>", "1"), ("<img src=x onerror=alert(1)>", "2")],
        ["<b>coluna</b>", "n"],
    )
    html = report_for(data)
    assert "<script>alert" not in html and "<img src=x" not in html
    assert "&lt;b&gt;coluna&lt;/b&gt;" in html
    assert "Content-Security-Policy" in html
    assert "http://" not in html and "https://" not in html  # nenhum recurso externo
    assert html.startswith("<!DOCTYPE html>")


def test_report_contents_for_sales_sample():
    data = load_file("vendas.csv", sales_csv()).data
    schema = infer_schema(data)
    result = apply_operations(data, schema, [RemoveDuplicates()])
    rule = Rule(RuleKind.NON_NEGATIVE, "quantidade", Severity.HIGH)
    treated = result.data
    html = report_for(treated, result.steps, [rule])
    for title in ("Resumo", "Qualidade dos dados", "Esquema", "Estatística descritiva",
                  "Regras de validação", "Potenciais valores atípicos", "Tratamento aplicado"):  # fmt: skip
        assert f"<h2>{title}</h2>" in html, title
    assert "Remover registros duplicados" in html
    assert "não atendida" in html  # a quantidade negativa plantada
