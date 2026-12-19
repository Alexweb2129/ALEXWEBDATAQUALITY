"""Regras de validação: casos positivos e negativos de cada regra.

Dígitos verificadores calculados à mão:

- CPF 529.982.247-25: 5·10 + 2·9 + 9·8 + 9·7 + 8·6 + 2·5 + 2·4 + 4·3 + 7·2 = 295;
  295 mod 11 = 9 → 11 − 9 = 2. Com o 2: 5·11 + 2·10 + … + 7·3 + 2·2 = 347;
  347 mod 11 = 6 → 11 − 6 = 5. Verificadores: 25.
- CNPJ 11.222.333/0001-81: pesos 5,4,3,2,9,8,7,6,5,4,3,2 → soma 102; 102 mod 11 = 3 →
  8. Com o 8, pesos 6,5,4,…,2 → 120; 120 mod 11 = 10 → 1. Verificadores: 81.
- CNPJ alfanumérico 12.ABC.345/01DE-35 (exemplo da Receita Federal): valor de cada
  caractere = código ASCII − 48 (A = 17, B = 18, …). Soma 459; 459 mod 11 = 8 → 3.
  Depois, soma 424; 424 mod 11 = 6 → 5. Verificadores: 35.
"""

from datetime import date

import pandas as pd
import pytest

from alexweb_core.quality import assess_quality
from alexweb_core.schema import convert, infer_schema
from alexweb_core.validation import (
    PRESET_PATTERNS,
    Rule,
    RuleError,
    RuleKind,
    Severity,
    check_pattern,
    check_rule,
    cnpj_check_digits,
    cpf_check_digits,
    evaluate_rule,
    is_valid_cep,
    is_valid_cnpj,
    is_valid_cpf,
    rules_from_json,
    rules_to_json,
    suggest_rules,
)

TODAY = date(2026, 12, 19)


def base(**columns) -> pd.DataFrame:
    return pd.DataFrame(columns, dtype="string")


def run(rule: Rule, data: pd.DataFrame):
    schema = infer_schema(data)
    return evaluate_rule(rule, data, convert(data, schema), schema, TODAY)


# --- Documentos ----------------------------------------------------------------------------


def test_cpf():
    assert cpf_check_digits("529982247") == "25"
    assert is_valid_cpf("529.982.247-25") and is_valid_cpf("52998224725")
    assert is_valid_cpf(" 529.982.247-25 ")
    assert not is_valid_cpf("529.982.247-24")  # verificador errado
    assert not is_valid_cpf("111.111.111-11")  # todos iguais
    assert not is_valid_cpf("529.982.247-2")  # dígito faltando
    assert not is_valid_cpf("abc.def.ghi-jk")


def test_cnpj_numeric_and_alphanumeric():
    assert cnpj_check_digits("112223330001") == "81"
    assert is_valid_cnpj("11.222.333/0001-81") and is_valid_cnpj("11222333000181")
    assert not is_valid_cnpj("11.222.333/0001-82")
    assert cnpj_check_digits("12ABC34501DE") == "35"
    assert is_valid_cnpj("12.ABC.345/01DE-35") and is_valid_cnpj("12abc34501de35")
    assert not is_valid_cnpj("12.ABC.345/01DE-36")
    assert not is_valid_cnpj("00.000.000/0000-00")
    assert not is_valid_cnpj("12.ABC.345/01DE-3X")  # verificadores são sempre dígitos


def test_cep():
    assert is_valid_cep("01310-100") and is_valid_cep("01310100")
    assert not is_valid_cep("0131-0100") and not is_valid_cep("1310100")
    assert not is_valid_cep("00000-000")


# --- Regras --------------------------------------------------------------------------------


def test_range_numeric():
    data = base(nota=["0", "5", "10", "11", "-1", None])
    result = run(Rule(RuleKind.RANGE, "nota", minimum=0, maximum=10), data)
    assert result.violated.tolist() == [False, False, False, True, True, False]
    assert result.checked == 5 and result.count == 2
    open_ended = run(Rule(RuleKind.RANGE, "nota", minimum=0), data)
    assert open_ended.count == 1


def test_range_dates_include_last_day():
    data = base(quando=["31/12/2023", "01/01/2024", "31/12/2024", "01/01/2025"])
    rule = Rule(RuleKind.RANGE, "quando", minimum="2024-01-01", maximum="2024-12-31")
    assert run(rule, data).violated.tolist() == [True, False, False, True]


def test_non_negative():
    # 23 valores, 1 deles texto: a coluna continua inteira (conformidade ≥ 95%).
    data = base(qtd=["0", "3", "-2", *["1"] * 19, "abc"])
    result = run(Rule(RuleKind.NON_NEGATIVE, "qtd"), data)
    # "abc" é não conforme com o tipo: já conta na validade e não é verificado pela regra.
    assert result.violated.tolist() == [False, False, True, *[False] * 19, False]
    assert result.checked == 22


def test_not_future():
    data = base(quando=["19/12/2026", "20/12/2026", "01/01/2020"])
    result = run(Rule(RuleKind.NOT_FUTURE, "quando"), data)
    assert result.violated.tolist() == [False, True, False]


def test_allowed_values():
    data = base(canal=["loja", "Site", " app ", "telefone", None])
    rule = Rule(RuleKind.ALLOWED, "canal", allowed=("loja", "site", "app"))
    assert run(rule, data).violated.tolist() == [False, False, False, True, False]
    strict = Rule(RuleKind.ALLOWED, "canal", allowed=("loja", "site", "app"), case_sensitive=True)
    assert run(strict, data).violated.tolist() == [False, True, False, True, False]


def test_pattern_presets():
    data = base(email=["ana@ex.com", "bia@ex", "c d@ex.com"])
    rule = Rule(RuleKind.PATTERN, "email", pattern=PRESET_PATTERNS["e-mail"])
    assert run(rule, data).violated.tolist() == [False, True, True]
    uf = base(uf=["SP", "XX", "sp"])
    rule = Rule(RuleKind.PATTERN, "uf", pattern=PRESET_PATTERNS["sigla de UF"])
    assert run(rule, uf).violated.tolist() == [False, True, True]


def test_document_rules_and_examples():
    data = base(cpf=["529.982.247-25", "529.982.247-24", "529.982.247-24", "111.111.111-11"])
    result = run(Rule(RuleKind.CPF, "cpf"), data)
    assert result.count == 3
    assert result.examples.iloc[0].tolist() == ["529.982.247-24", 2]


def test_incompatible_rule_is_reported_not_applied():
    data = base(nome=["Ana", "Bia"])
    result = run(Rule(RuleKind.NON_NEGATIVE, "nome"), data)
    assert result.error and result.count == 0 and result.checked == 0
    schema = infer_schema(data)
    with pytest.raises(RuleError, match="não existe"):
        check_rule(Rule(RuleKind.CPF, "outra"), schema)
    with pytest.raises(RuleError, match="mínimo é maior"):
        check_rule(
            Rule(RuleKind.RANGE, "nome", minimum=5, maximum=1), infer_schema(base(nome=["1"]))
        )


def test_dangerous_or_invalid_patterns_are_refused():
    for pattern in ["(a+)+", "(\\d*)*x", "([a-z]+){2,}", "", "(", "x" * 201]:
        with pytest.raises(RuleError):
            check_pattern(pattern)
    check_pattern(PRESET_PATTERNS["telefone brasileiro"])


# --- Integração com o DQS ------------------------------------------------------------------


def test_overlapping_rules_do_not_change_validity():
    data = base(nota=["5", "-1", "20"])
    schema = infer_schema(data)
    typed = convert(data, schema)
    one = Rule(RuleKind.RANGE, "nota", minimum=0, maximum=10)
    two = Rule(RuleKind.NON_NEGATIVE, "nota")
    outcomes = [evaluate_rule(r, data, typed, schema, TODAY).outcome() for r in (one, two)]
    alone = assess_quality(data, schema, typed, rules=(outcomes[0],))
    both = assess_quality(data, schema, typed, rules=tuple(outcomes))
    assert alone.dimensions["validade"].affected == both.dimensions["validade"].affected == 2
    assert both.validity.by_rule["ocorrencias"].tolist() == [2, 1]


def test_high_severity_becomes_alert():
    data = base(cpf=["529.982.247-24"])
    schema = infer_schema(data)
    typed = convert(data, schema)
    result = evaluate_rule(Rule(RuleKind.CPF, "cpf", Severity.HIGH), data, typed, schema, TODAY)
    report = assess_quality(data, schema, typed, rules=(result.outcome(),))
    assert len(report.alerts) == 1


# --- Arquivo de regras e sugestões ---------------------------------------------------------


def test_json_round_trip():
    rules = [
        Rule(RuleKind.RANGE, "nota", Severity.HIGH, minimum=0, maximum=10.5),
        Rule(RuleKind.ALLOWED, "canal", allowed=("loja", "site"), case_sensitive=True),
        Rule(RuleKind.PATTERN, "email", pattern=PRESET_PATTERNS["e-mail"]),
        Rule(RuleKind.RANGE, "quando", minimum="2024-01-01"),
        Rule(RuleKind.CPF, "cpf"),
    ]
    assert rules_from_json(rules_to_json(rules)) == rules


@pytest.mark.parametrize(
    "text",
    [
        "não é json",
        '{"formato": "outro", "regras": []}',
        '{"formato": "alexweb-data-quality/regras", "regras": [{"kind": "XYZ", "column": "a"}]}',
        '{"formato": "alexweb-data-quality/regras", "regras": [{"column": "a"}]}',
        '{"formato": "alexweb-data-quality/regras", "regras": [{"kind": "PATTERN", '
        '"column": "a", "pattern": "(a+)+"}]}',
    ],
)
def test_invalid_rule_files_are_refused(text):
    with pytest.raises(RuleError):
        rules_from_json(text)


def test_suggestions():
    data = base(
        cliente_cpf=["529.982.247-25", "111.444.777-35"] * 3,
        quantidade=["1", "2", "3", "4", "5", "6"],
        vencimento=["01/01/2027"] * 6,
        data_venda=["01/01/2024"] * 6,
        canal=["site", "SITE", "loja", "loja", "loja", "site"],
    )
    kinds = {s.rule.column: s.rule for s in suggest_rules(data, infer_schema(data))}
    assert kinds["cliente_cpf"].kind is RuleKind.CPF
    assert kinds["cliente_cpf"].severity is Severity.HIGH
    assert kinds["quantidade"].kind is RuleKind.NON_NEGATIVE
    assert kinds["data_venda"].kind is RuleKind.NOT_FUTURE
    assert "vencimento" not in kinds  # pode estar no futuro
    assert set(kinds["canal"].allowed) == {"site", "loja"}  # sem a variante "SITE"
