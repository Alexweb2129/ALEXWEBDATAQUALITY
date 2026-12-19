"""Aplicação das regras de validação a uma base.

Valores ausentes não são verificados (a ausência é tratada só na completude). Valores
não conformes com o tipo também não são verificados pelas regras de número e de data: já
contam como não conformes na validade e não seriam contados duas vezes de todo modo.
"""

import re
from dataclasses import dataclass
from datetime import date

import pandas as pd

from alexweb_core.quality import RuleOutcome
from alexweb_core.schema import DatasetSchema, TypedDataset
from alexweb_core.validation.documents import is_valid_cep, is_valid_cnpj, is_valid_cpf
from alexweb_core.validation.rules import (
    TEMPORAL,
    Rule,
    RuleError,
    RuleKind,
    Severity,
    check_rule,
)

MAX_EXAMPLES = 10

_DOCUMENTS = {RuleKind.CPF: is_valid_cpf, RuleKind.CNPJ: is_valid_cnpj, RuleKind.CEP: is_valid_cep}


@dataclass(frozen=True)
class RuleResult:
    """Resultado de uma regra.

    Attributes:
        violated: máscara dos registros que não atendem à regra.
        checked: valores verificados (preenchidos e, nas regras de número e data,
            conformes com o tipo).
        examples: colunas ``valor`` e ``ocorrencias`` dos valores não conformes mais
            frequentes (até 10).
        error: motivo quando a regra não pôde ser aplicada (ela fica fora da avaliação).
    """

    rule: Rule
    violated: pd.Series
    checked: int
    examples: pd.DataFrame
    error: str | None = None

    @property
    def count(self) -> int:
        return int(self.violated.sum())

    @property
    def share(self) -> float | None:
        return self.count / self.checked if self.checked else None

    @property
    def passed(self) -> bool:
        return self.error is None and self.count == 0

    def outcome(self) -> RuleOutcome:
        """Forma usada pela dimensão Validade do DQS."""
        return RuleOutcome(
            f"{self.rule.column}: {self.rule.label}",
            self.rule.column,
            self.violated,
            critical=self.rule.severity is Severity.HIGH,
        )


def _on_text(values: pd.Series, test) -> tuple[pd.Series, pd.Series]:
    """Aplica um teste ao texto de cada valor distinto (mais rápido em colunas repetitivas)."""
    text = values.dropna().astype(str).str.strip()
    distinct = text.drop_duplicates()
    verdict = dict(zip(distinct, (test(v) for v in distinct), strict=True))
    ok = text.map(verdict).astype(bool)
    return ~ok, text


def _bounds(rule: Rule, temporal: bool):
    if not temporal:
        return rule.minimum, rule.maximum
    convert = lambda v: None if v is None else pd.Timestamp(v)  # noqa: E731
    low, high = convert(rule.minimum), convert(rule.maximum)
    if high is not None:
        high = high + pd.Timedelta(days=1) - pd.Timedelta(1)  # inclui o dia inteiro
    return low, high


def evaluate_rule(
    rule: Rule,
    raw: pd.DataFrame,
    typed: TypedDataset,
    schema: DatasetSchema,
    today: date | None = None,
) -> RuleResult:
    """Aplica uma regra e devolve os registros que não a atendem."""
    empty = pd.Series(False, index=raw.index)
    no_examples = pd.DataFrame(columns=["valor", "ocorrencias"])
    try:
        check_rule(rule, schema)
    except RuleError as error:
        return RuleResult(rule, empty, 0, no_examples, str(error))

    column = rule.column
    if rule.kind in (RuleKind.RANGE, RuleKind.NON_NEGATIVE, RuleKind.NOT_FUTURE):
        values = typed.data[column].dropna()
        if rule.kind is RuleKind.NON_NEGATIVE:
            bad = values < 0
        elif rule.kind is RuleKind.NOT_FUTURE:
            limit = pd.Timestamp(today or date.today()) + pd.Timedelta(days=1)
            bad = values >= limit
        else:
            low, high = _bounds(rule, schema[column].kind in TEMPORAL)
            bad = pd.Series(False, index=values.index)
            if low is not None:
                bad |= values < low
            if high is not None:
                bad |= values > high
        bad = bad.astype(bool)
        shown = raw.loc[bad.index, column].astype(str).str.strip()
    else:
        if rule.kind is RuleKind.ALLOWED:
            fold = (lambda v: v) if rule.case_sensitive else str.casefold
            allowed = {fold(v.strip()) for v in rule.allowed}
            test = lambda v: fold(v) in allowed  # noqa: E731
        elif rule.kind is RuleKind.PATTERN:
            compiled = re.compile(rule.pattern)
            test = lambda v: compiled.fullmatch(v) is not None  # noqa: E731
        else:
            test = _DOCUMENTS[rule.kind]
        bad, shown = _on_text(raw[column], test)

    violated = empty.copy()
    violated.loc[bad[bad].index] = True
    examples = (
        shown[bad].value_counts().head(MAX_EXAMPLES).rename("ocorrencias").rename_axis("valor")
    ).reset_index()
    return RuleResult(rule, violated, len(bad), examples)


def evaluate_rules(
    rules: list[Rule],
    raw: pd.DataFrame,
    typed: TypedDataset,
    schema: DatasetSchema,
    today: date | None = None,
) -> list[RuleResult]:
    return [evaluate_rule(rule, raw, typed, schema, today) for rule in rules]
