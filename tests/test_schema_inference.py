"""Inferência do esquema e alterações feitas pelo usuário.

O caso principal usa tests/fixtures/esquema/vendas.csv, uma base de 12 pedidos cuja
classificação correta (gabarito) foi definida à mão, coluna a coluna.
"""

from pathlib import Path

import pandas as pd
import pytest

from alexweb_core.config import CONFORMITY_THRESHOLD
from alexweb_core.ingestion import ImportOptions, load_file
from alexweb_core.schema import (
    ALLOWED_STAT_KINDS,
    DataKind,
    DateOrder,
    NumberFormat,
    StatKind,
    evaluate_column,
    infer_column,
    infer_schema,
    name_suggests_identifier,
)

FIXTURES = Path(__file__).parent / "fixtures" / "esquema"

T, I, D, DT, B = (  # noqa: E741 - abreviações locais dos tipos
    DataKind.TEXT,
    DataKind.INTEGER,
    DataKind.DECIMAL,
    DataKind.DATE,
    DataKind.BOOLEAN,
)

# Gabarito de vendas.csv: (tipo, natureza, valores conformes de 12).
EXPECTED_SALES = {
    "id_pedido": (I, StatKind.IDENTIFIER, 12),
    # 31/02/2024 não existe: 11 de 12 datas (91,7%) ficam abaixo do limiar de 95%.
    "data_pedido": (T, StatKind.NOMINAL, 12),
    "cliente_cpf": (T, StatKind.IDENTIFIER, 12),
    "cep_entrega": (T, StatKind.IDENTIFIER, 12),
    "uf": (T, StatKind.NOMINAL, 12),
    "canal": (T, StatKind.NOMINAL, 12),
    "quantidade": (I, StatKind.DISCRETE, 12),
    "valor_total": (D, StatKind.CONTINUOUS, 12),
    "desconto": (D, StatKind.CONTINUOUS, 12),
    "pago": (B, StatKind.BINARY, 12),
    "satisfacao": (T, StatKind.NOMINAL, 12),
    "observacao": (T, StatKind.FREE_TEXT, 12),
}


def s(*values) -> pd.Series:
    return pd.Series(values, dtype="string")


@pytest.fixture(scope="module")
def sales():
    path = FIXTURES / "vendas.csv"
    return load_file(path.name, path.read_bytes(), ImportOptions()).data


def test_sales_fixture_matches_ground_truth(sales):
    schema = infer_schema(sales)
    assert list(schema.columns) == list(EXPECTED_SALES)
    found = {c.name: (c.kind, c.stat_kind, c.n_conforming) for c in schema}
    assert found == EXPECTED_SALES


def test_sales_fixture_details(sales):
    schema = infer_schema(sales)
    assert schema["valor_total"].unit is None  # só 1 de 12 valores tem R$
    assert schema["valor_total"].number_format is NumberFormat.BR
    assert schema["desconto"].unit == "%"
    assert any("91,7%" in note for note in schema["data_pedido"].notes)
    assert schema["data_pedido"].reason.startswith("Valores mistos: 91,7% são do tipo data")
    assert schema["data_pedido"].stat_kind in ALLOWED_STAT_KINDS[schema["data_pedido"].kind]
    assert schema.ambiguous_columns == []


def test_user_override_to_date_reports_nonconforming(sales):
    column = evaluate_column(sales["data_pedido"], "data_pedido", DataKind.DATE)
    assert column.kind is DataKind.DATE
    assert column.stat_kind is StatKind.TEMPORAL
    assert (column.n_valid, column.n_conforming) == (12, 11)
    assert column.nonconforming_examples == ("31/02/2024",)
    assert column.user_defined


def test_every_inferred_stat_kind_is_allowed(sales):
    for column in infer_schema(sales):
        assert column.stat_kind in ALLOWED_STAT_KINDS[column.kind], column.name


# --- Critérios de aceite da v0.2 ---------------------------------------------------------


def test_leading_zeros_are_kept_as_identifier_text():
    for name, values in {
        "cpf": ("01234567890", "12345678909", "98765432100"),
        "cep": ("01310100", "20040002", "30130010"),
        "codigo": ("007", "010", "123"),
    }.items():
        column = infer_column(s(*values), name)
        assert (column.kind, column.stat_kind) == (T, StatKind.IDENTIFIER), name


def test_formatted_identifiers_follow_patterns():
    assert infer_column(s("123.456.789-09", "987.654.321-00"), "x").stat_kind is (
        StatKind.IDENTIFIER
    )
    assert infer_column(s("12.345.678/0001-95", "11.222.333/0001-81"), "x").stat_kind is (
        StatKind.IDENTIFIER
    )
    assert infer_column(s("ana@ex.com", "bia@ex.com.br", "c@d.org"), "contato").stat_kind is (
        StatKind.IDENTIFIER
    )


def test_fixed_length_long_codes_stay_text():
    column = infer_column(s("12345678", "87654321", "11223344"), "x")
    assert (column.kind, column.stat_kind) == (T, StatKind.IDENTIFIER)


def test_brazilian_number_format():
    column = infer_column(s("1.234,56", "10,00", "3.000,5"), "valor")
    assert column.kind is D
    assert column.number_format is NumberFormat.BR
    assert not column.ambiguous


def test_international_number_format():
    column = infer_column(s("1,234.56", "10.00", "3,000.5"), "valor")
    assert column.kind is D
    assert column.number_format is NumberFormat.INTL


def test_ambiguous_thousands_follow_preference():
    values = s("1.234", "2.500", "3.000")
    br = infer_column(values, "x", prefer=NumberFormat.BR)
    intl = infer_column(values, "x", prefer=NumberFormat.INTL)
    assert (br.kind, br.number_format, br.ambiguous) == (I, NumberFormat.BR, True)
    assert (intl.kind, intl.number_format, intl.ambiguous) == (D, NumberFormat.INTL, True)


def test_plain_decimals_are_not_ambiguous():
    # "1.5" só é válido no formato internacional; "10" vale nos dois com o mesmo valor.
    column = infer_column(s("1.5", "10", "2.25"), "x")
    assert (column.kind, column.number_format, column.ambiguous) == (D, NumberFormat.INTL, False)


def test_ambiguous_dates_ask_the_user():
    column = infer_column(s("03/04/2024", "05/06/2024", "01/02/2024"), "data")
    assert column.kind is DT
    assert column.date_order is DateOrder.DMY
    assert column.ambiguous
    assert column.notes


def test_unambiguous_dates():
    dmy = infer_column(s("03/04/2024", "25/12/2024"), "data")
    mdy = infer_column(s("03/04/2024", "12/25/2024"), "data")
    assert (dmy.date_order, dmy.ambiguous) == (DateOrder.DMY, False)
    assert (mdy.date_order, mdy.ambiguous) == (DateOrder.MDY, False)
    iso = infer_column(s("2024-03-04", "2024-12-25"), "data")
    assert (iso.kind, iso.ambiguous) == (DT, False)


def test_datetime_detected_from_time_component():
    column = infer_column(s("2024-03-04 10:30:00", "2024-03-05 00:00:00"), "quando")
    assert column.kind is DataKind.DATETIME
    assert infer_column(s("2024-03-04 00:00:00"), "q").kind is DT


# --- Limiar de conformidade ------------------------------------------------------------


def test_threshold_boundary():
    """19 números e 1 texto = 95%: atinge o limiar. 18 e 2 = 90%: não atinge."""
    assert CONFORMITY_THRESHOLD == 0.95
    at = infer_column(s(*[str(i) for i in range(19)], "x"), "n")
    below = infer_column(s(*[str(i) for i in range(18)], "x", "y"), "n")
    assert at.kind is I
    assert (at.n_valid, at.n_conforming) == (20, 19)
    assert at.nonconforming_examples == ("x",)
    assert below.kind is T
    assert any("90%" in note for note in below.notes)


def test_conformity_counts_rows_not_distinct_values():
    # 1 valor distinto inválido entre 2, mas apenas 1 linha em 21 (4,8%).
    values = s(*(["10"] * 20), "abc")
    column = infer_column(values, "n")
    assert column.kind is I
    assert (column.n_valid, column.n_conforming) == (21, 20)


# --- Natureza estatística ----------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "values", "expected"),
    [
        ("x", ("a",) * 5, StatKind.CONSTANT),
        ("x", (pd.NA,) * 3, StatKind.EMPTY),
        ("x", ("1", "0", "1", "0"), StatKind.BINARY),
        ("x", ("M", "F", "F"), StatKind.BINARY),
        ("seq", tuple(str(i) for i in range(1, 11)), StatKind.IDENTIFIER),
        ("idade", tuple(str(i) for i in (30, 41, 30, 25, 57)), StatKind.DISCRETE),
        ("cod_cidade", ("10", "20", "10", "30", "20", "10"), StatKind.NOMINAL),
        ("peso", ("70,5", "80,2", "65,0"), StatKind.CONTINUOUS),
    ],
)
def test_stat_kind_suggestions(name, values, expected):
    assert infer_column(s(*values), name).stat_kind is expected


def test_name_hint_is_accent_and_case_insensitive():
    assert name_suggests_identifier("Código do Cliente")
    assert name_suggests_identifier("ID")
    assert name_suggests_identifier("cliente_id")
    assert not name_suggests_identifier("idade")
    assert not name_suggests_identifier("valido")


def test_every_column_has_reason():
    column = infer_column(s("1", "2", "3"), "x")
    assert column.reason.endswith(".")
    assert "números inteiros" in column.reason


# --- Alterações do usuário -----------------------------------------------------------


def test_override_number_format_changes_values():
    values = s("1.234", "2.500")
    column = evaluate_column(values, "x", DataKind.DECIMAL, number_format=NumberFormat.INTL)
    assert (column.n_conforming, column.number_format) == (2, NumberFormat.INTL)


def test_override_incompatible_stat_kind_falls_back():
    column = evaluate_column(s("1", "2"), "x", DataKind.DATE, stat_kind=StatKind.NOMINAL)
    assert column.stat_kind is not StatKind.NOMINAL
    assert column.stat_kind in ALLOWED_STAT_KINDS[DataKind.DATE]
    assert column.n_conforming == 0
    assert any("não é compatível" in note for note in column.notes)


def test_ordinal_requires_category_order():
    values = s("ruim", "bom", "ótimo", "bom")
    without = evaluate_column(values, "x", DataKind.TEXT, StatKind.ORDINAL)
    assert any("ordem" in note for note in without.notes)
    order = ("ruim", "regular", "bom", "ótimo")
    column = evaluate_column(values, "x", DataKind.TEXT, StatKind.ORDINAL, category_order=order)
    assert column.category_order == order
    assert not column.notes


def test_override_to_text_keeps_everything_conforming():
    column = evaluate_column(s("1,5", "x"), "x", DataKind.TEXT, StatKind.NOMINAL)
    assert (column.kind, column.stat_kind, column.conformity) == (T, StatKind.NOMINAL, 1.0)


def test_integer_sequences_and_two_value_columns():
    ordered = [str(i) for i in range(1, 13)]
    assert infer_column(s(*ordered), "n").stat_kind is StatKind.IDENTIFIER
    # Os mesmos inteiros consecutivos, embaralhados (como x do quarteto de Anscombe),
    # são medidas: a numeração de linhas aparece em ordem.
    shuffled = ["10", "8", "13", "9", "11", "14", "6", "4", "12", "7", "5"]
    assert infer_column(s(*shuffled), "x").stat_kind is StatKind.DISCRETE
    # Dois códigos vizinhos são categorias; dois valores distantes, quantidades.
    assert infer_column(s("0", "1", "1", "0"), "flag").stat_kind is StatKind.BINARY
    assert infer_column(s("8", "8", "8", "19"), "x4").stat_kind is StatKind.DISCRETE
