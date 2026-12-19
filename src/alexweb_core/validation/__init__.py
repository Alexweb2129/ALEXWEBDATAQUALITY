"""Regras de validação: catálogo declarativo, motor e sugestões."""

from alexweb_core.validation.documents import (
    cnpj_check_digits,
    cpf_check_digits,
    is_valid_cep,
    is_valid_cnpj,
    is_valid_cpf,
)
from alexweb_core.validation.engine import RuleResult, evaluate_rule, evaluate_rules
from alexweb_core.validation.rules import (
    APPLIES_TO,
    PRESET_PATTERNS,
    TEMPORAL,
    Rule,
    RuleError,
    RuleKind,
    Severity,
    check_pattern,
    check_rule,
    rules_from_json,
    rules_to_json,
)
from alexweb_core.validation.suggestions import Suggestion, suggest_rules

__all__ = [
    "APPLIES_TO",
    "PRESET_PATTERNS",
    "TEMPORAL",
    "Rule",
    "RuleError",
    "RuleKind",
    "RuleResult",
    "Severity",
    "Suggestion",
    "check_pattern",
    "check_rule",
    "cnpj_check_digits",
    "cpf_check_digits",
    "evaluate_rule",
    "evaluate_rules",
    "is_valid_cep",
    "is_valid_cnpj",
    "is_valid_cpf",
    "rules_from_json",
    "rules_to_json",
    "suggest_rules",
]
