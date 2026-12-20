"""Tratamento: operações, histórico, desfazer e o exemplo calculado à mão do DQS."""

import pandas as pd
import pytest

from alexweb_core.datasets import SALES_ISSUES, sales_csv
from alexweb_core.ingestion import load_file
from alexweb_core.quality import QualityConfig, RuleOutcome, assess_quality
from alexweb_core.schema import (
    DataKind,
    DatasetSchema,
    NumberFormat,
    StatKind,
    convert,
    evaluate_column,
    infer_schema,
)
from alexweb_core.treatment import (
    CaseMode,
    ChangeCase,
    ImputationMethod,
    Impute,
    MarkNonconformingMissing,
    RemoveDuplicates,
    RemoveRows,
    ReplaceValue,
    RowCondition,
    StandardizeDates,
    TrimSpaces,
    UnifyVariants,
    apply_operations,
    compare_numeric,
    compare_overview,
    compare_quality,
    decimals_in,
    format_number,
    propose_imputation,
    refresh_schema,
)


def frame(rows, columns):
    return pd.DataFrame(rows, columns=columns, dtype="string")


# Exemplo de docs/metodologia/dqs.md (o mesmo de tests/test_quality.py).
EXAMPLE = frame(
    [
        ("1", "São Paulo", "100"),
        ("2", "são paulo", "250"),
        ("3", None, "-30"),
        ("3", "Rio", "80"),
        ("5", "Rio ", None),
    ],
    ["id", "cidade", "valor"],
)
SCHEMA = infer_schema(EXAMPLE)


def assess(data, schema=None):
    schema = schema or infer_schema(data)
    typed = convert(data, schema)
    rule = RuleOutcome("valor ≥ 0", "valor", (typed.data["valor"] < 0).fillna(False))
    return assess_quality(data, schema, typed, QualityConfig(key_columns=("id",)), (rule,))


def test_hand_calculated_treatment_reaches_91_5():
    # Aparar espaços, unificar a caixa e imputar valor pela mediana de
    # {100, 250, −30, 80} = (80 + 100)/2 = 90 → C = 14/15, U = 0,8, K = 1, V = 13/14
    proposal = propose_imputation(EXAMPLE, SCHEMA, "valor", ImputationMethod.MEDIAN)
    assert proposal.operation.value == "90"
    assert proposal.n_missing == 1
    ops = [TrimSpaces("cidade"), UnifyVariants("cidade"), proposal.operation]
    result = apply_operations(EXAMPLE, SCHEMA, ops)
    assert result.data["cidade"].tolist()[:2] == ["São Paulo", "São Paulo"]
    assert result.data["cidade"].tolist()[3:] == ["Rio", "Rio"]
    assert result.data.loc[4, "valor"] == "90"
    assert result.n_imputed == 1
    assert result.imputed_share == pytest.approx(1 / 15)  # 6,7%
    report = assess(result.data, refresh_schema(result.data, SCHEMA))
    expected = 100 * (14 / 15 + 0.8 + 1 + 13 / 14) / 4
    assert report.score.value == pytest.approx(expected, abs=1e-9)
    assert round(report.score.value, 1) == 91.5


def test_steps_measure_effect():
    ops = [TrimSpaces("cidade"), UnifyVariants("cidade"), RemoveDuplicates(("id",))]
    result = apply_operations(EXAMPLE, SCHEMA, ops)
    trim, unify, dedup = result.steps
    assert (trim.cells_changed, trim.rows_removed) == (1, 0)  # "Rio " → "Rio"
    assert unify.cells_changed == 1  # "são paulo" → "São Paulo"
    assert unify.examples.iloc[0].to_dict() == {
        "registro": 2, "coluna": "cidade", "antes": "são paulo", "depois": "São Paulo"
    }  # fmt: skip
    assert (dedup.rows_removed, dedup.removed) == (1, (4,))  # o segundo id 3
    assert result.data.index.tolist() == [0, 1, 2, 4]  # índice original preservado


def test_original_is_never_modified_and_undo_is_exact():
    original = EXAMPLE.copy()
    ops = [
        TrimSpaces("cidade"),
        RemoveDuplicates(),
        propose_imputation(EXAMPLE, SCHEMA, "valor", ImputationMethod.MEAN).operation,
        RemoveRows("cidade", RowCondition.MISSING),
    ]
    states = [apply_operations(EXAMPLE, SCHEMA, ops[:k]).data for k in range(len(ops) + 1)]
    pd.testing.assert_frame_equal(EXAMPLE, original)
    pd.testing.assert_frame_equal(states[0], original)
    # desfazer = reaplicar sem a última operação: volta exatamente ao estado anterior
    for k in range(len(ops), 0, -1):
        undone = apply_operations(EXAMPLE, SCHEMA, ops[: k - 1]).data
        pd.testing.assert_frame_equal(undone, states[k - 1])


def test_mean_imputation_rounds_integer_column():
    # média de {100, 250, −30, 80} = 400/4 = 100 (exata)
    p = propose_imputation(EXAMPLE, SCHEMA, "valor", ImputationMethod.MEAN)
    assert p.operation.value == "100"
    data = frame([("1",), ("2",), ("2",), (None,)], ["n"])
    p = propose_imputation(data, infer_schema(data), "n", ImputationMethod.MEAN)
    assert p.operation.value == "2"  # 5/3 = 1,67 → 2 (inteiros)
    assert "arredondada" in p.note


def test_decimal_imputation_keeps_column_decimals_and_format():
    data = frame([("1,25",), ("2,50",), ("3,10",), (None,)], ["preco"])
    schema = infer_schema(data)
    p = propose_imputation(data, schema, "preco", ImputationMethod.MEAN)
    # (1,25 + 2,5 + 3,1)/3 = 6,85/3 = 2,28333… → 2,28 (2 casas, formato brasileiro)
    assert p.operation.value == "2,28"


def test_format_number_and_decimals():
    assert format_number(2.5, NumberFormat.BR, 0) == "3"  # metade para cima
    assert format_number(-2.5, NumberFormat.INTL, 0) == "-3"
    assert format_number(1234.5, NumberFormat.BR, 2) == "1234,50"
    assert format_number(-0.001, NumberFormat.INTL, 2) == "0.00"
    assert decimals_in(pd.Series(["1,5", "R$ 2,25", "3"]), NumberFormat.BR) == 2


def test_mode_imputation_and_ties():
    data = frame([("b",), ("a",), ("a",), ("b",), (None,)], ["x"])
    p = propose_imputation(data, infer_schema(data), "x", ImputationMethod.MODE)
    assert p.operation.value == "b"  # empate 2 a 2: vale o primeiro na base
    assert "empatados" in p.note
    unique = frame([("a",), ("b",), (None,)], ["x"])
    with pytest.raises(ValueError, match="moda"):
        propose_imputation(unique, infer_schema(unique), "x", ImputationMethod.MODE)


def test_imputation_refusals():
    with pytest.raises(ValueError, match="numérica"):
        propose_imputation(EXAMPLE, SCHEMA, "cidade", ImputationMethod.MEDIAN)
    with pytest.raises(ValueError, match="compatível"):
        propose_imputation(EXAMPLE, SCHEMA, "valor", ImputationMethod.CONSTANT, "abc")
    p = propose_imputation(EXAMPLE, SCHEMA, "valor", ImputationMethod.CONSTANT, " 0 ")
    assert p.operation.value == "0"


def test_nonconforming_marked_missing_then_imputed():
    data = frame([("10",), ("20",), ("abc",), ("30",), ("40",), ("50",)], ["v"])
    column = evaluate_column(data["v"], "v", DataKind.INTEGER, StatKind.DISCRETE, NumberFormat.BR)
    schema = DatasetSchema({"v": column})
    first = propose_imputation(data, schema, "v", ImputationMethod.MEDIAN)
    assert "não conformes" in first.note
    assert first.n_missing == 0  # "abc" não é ausente: nada a imputar ainda
    marked = apply_operations(data, schema, [MarkNonconformingMissing("v")])
    assert marked.steps[0].cells_changed == 1
    p = propose_imputation(marked.data, schema, "v", ImputationMethod.MEDIAN)
    assert p.operation.value == "30"  # mediana de 10, 20, 30, 40, 50
    result = apply_operations(data, schema, [MarkNonconformingMissing("v"), p.operation])
    assert result.n_imputed == 1


def test_imputed_cell_counts_until_set_missing_again():
    ops = [Impute("valor", ImputationMethod.CONSTANT, "0"), ReplaceValue("valor", "0", "")]
    result = apply_operations(EXAMPLE, SCHEMA, ops)
    assert result.steps[0].cells_imputed == 1
    assert result.n_imputed == 0


def test_remove_rows_conditions():
    def remaining(condition, value=None, column="valor"):
        ops = [RemoveRows(column, condition, value)]
        return apply_operations(EXAMPLE, SCHEMA, ops).data.index.tolist()

    assert remaining(RowCondition.MISSING) == [0, 1, 2, 3]
    assert remaining(RowCondition.LESS, "0") == [0, 1, 3, 4]  # −30 sai; ausente fica
    assert remaining(RowCondition.GREATER, "99") == [2, 3, 4]
    # comparação sem espaços nas pontas: "Rio " também sai
    assert remaining(RowCondition.EQUALS, "Rio", "cidade") == [0, 1, 2]
    with pytest.raises(ValueError, match="numérica ou de data"):
        remaining(RowCondition.LESS, "5", "cidade")
    with pytest.raises(ValueError, match="compatível"):
        remaining(RowCondition.LESS, "x")


def test_case_and_replace():
    up = apply_operations(EXAMPLE, SCHEMA, [ChangeCase("cidade", CaseMode.UPPER)]).data
    assert up["cidade"].tolist()[:2] == ["SÃO PAULO", "SÃO PAULO"]
    replaced = apply_operations(EXAMPLE, SCHEMA, [ReplaceValue("cidade", "Rio", "Rio de Janeiro")])
    assert replaced.data["cidade"].tolist()[3:] == ["Rio de Janeiro", "Rio de Janeiro"]
    assert replaced.steps[0].cells_changed == 2


def test_dtype_stays_text():
    ops = [TrimSpaces("cidade"), UnifyVariants("cidade"), ChangeCase("cidade", CaseMode.LOWER)]
    result = apply_operations(EXAMPLE, SCHEMA, ops)
    assert all(str(t) == "string" for t in result.data.dtypes)


def test_missing_column_is_refused():
    with pytest.raises(ValueError, match="inexistente"):
        apply_operations(EXAMPLE, SCHEMA, [TrimSpaces("nada")])


def test_sales_sample_treatment_fixes_planted_issues():
    data = load_file("vendas.csv", sales_csv()).data
    schema = infer_schema(data)
    before = assess_quality(data, schema, convert(data, schema))
    ops = [
        RemoveDuplicates(),
        TrimSpaces("uf"),
        UnifyVariants("canal"),
        StandardizeDates("data_pedido"),
    ]
    result = apply_operations(data, schema, ops)
    dedup, trim, unify, dates = result.steps
    assert dedup.rows_removed == SALES_ISSUES["registros_duplicados"]
    assert trim.cells_changed == SALES_ISSUES["espacos_extras"]
    assert unify.cells_changed == SALES_ISSUES["variantes_de_caixa"]
    assert dates.cells_changed == SALES_ISSUES["data_em_outro_formato"]
    after_schema = refresh_schema(result.data, schema)
    after = assess_quality(result.data, after_schema, convert(result.data, after_schema))
    assert after.dimensions["unicidade"].affected == 0
    assert after.dimensions["consistencia"].affected == 0
    assert after.score.value > before.score.value
    assert after_schema["id_pedido"].n_valid == 300  # contagens do esquema recalculadas

    overview = compare_overview(data, result.data).set_index("medida")
    assert overview.loc["Registros"].tolist() == [303, 300]
    quality = compare_quality(before, after).set_index("medida")
    assert quality.loc["Data Quality Score", "depois"] == after.score.value


def test_compare_numeric():
    schema = SCHEMA
    p = propose_imputation(EXAMPLE, schema, "valor", ImputationMethod.MEDIAN)
    result = apply_operations(EXAMPLE, schema, [p.operation])
    table = compare_numeric(
        convert(EXAMPLE, schema).data, convert(result.data, schema).data, ["valor"]
    ).set_index("medida")
    assert table.loc["n válido"].tolist()[1:] == [4, 5]
    # média antes 400/4 = 100; depois (400 + 90)/5 = 98
    assert table.loc["Média", "antes"] == 100
    assert table.loc["Média", "depois"] == pytest.approx(98)
