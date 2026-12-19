"""Regras de validação declarativas: cada regra é um dado, não um código.

Uma regra diz **o que** verificar (tipo, coluna, parâmetros e severidade). Por ser um
dado simples, pode ser salva em JSON, reaplicada a outra base e lida por pessoas.
"""

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from enum import StrEnum

from alexweb_core.schema import DataKind, DatasetSchema

NUMERIC = (DataKind.INTEGER, DataKind.DECIMAL)
TEMPORAL = (DataKind.DATE, DataKind.DATETIME)
MAX_PATTERN_LENGTH = 200
MAX_ALLOWED_VALUES = 500
MAX_RULES = 200
RULESET_VERSION = 1


class RuleKind(StrEnum):
    """Tipos de regra do catálogo."""

    RANGE = "intervalo"
    NON_NEGATIVE = "não negativo"
    ALLOWED = "valores permitidos"
    PATTERN = "formato"
    NOT_FUTURE = "data não futura"
    CPF = "CPF"
    CNPJ = "CNPJ"
    CEP = "CEP"


class Severity(StrEnum):
    """Severidade: ordena os problemas; não altera o DQS. "Alta" gera alerta crítico."""

    LOW = "baixa"
    MEDIUM = "média"
    HIGH = "alta"


# Tipos de coluna em que cada regra se aplica (None: qualquer tipo; usa o texto original).
APPLIES_TO: dict[RuleKind, tuple[DataKind, ...] | None] = {
    RuleKind.RANGE: NUMERIC + TEMPORAL,
    RuleKind.NON_NEGATIVE: NUMERIC,
    RuleKind.NOT_FUTURE: TEMPORAL,
    RuleKind.ALLOWED: None,
    RuleKind.PATTERN: None,
    RuleKind.CPF: (DataKind.TEXT,),
    RuleKind.CNPJ: (DataKind.TEXT,),
    RuleKind.CEP: (DataKind.TEXT,),
}

SUGGESTIONS: dict[RuleKind, str] = {
    RuleKind.RANGE: "Confira a origem dos valores fora do intervalo; corrija ou marque-os "
    "como ausentes no tratamento.",
    RuleKind.NON_NEGATIVE: "Verifique se o sinal negativo é um erro de digitação ou um "
    "lançamento de estorno, que talvez deva ficar em outra coluna.",
    RuleKind.ALLOWED: "Padronize as grafias equivalentes ou acrescente à lista os valores "
    "legítimos que faltam.",
    RuleKind.PATTERN: "Padronize o formato na origem ou no tratamento.",
    RuleKind.NOT_FUTURE: "Confira se a data foi digitada com o ano ou a ordem dia/mês trocados.",
    RuleKind.CPF: "Solicite o documento novamente; um dígito verificador incorreto indica "
    "erro de digitação.",
    RuleKind.CNPJ: "Solicite o documento novamente; um dígito verificador incorreto indica "
    "erro de digitação.",
    RuleKind.CEP: "Confira o CEP com o endereço; o formato correto é 12345-678.",
}

# Formatos prontos para a regra de formato (expressões regulares simples e seguras).
PRESET_PATTERNS: dict[str, str] = {
    "e-mail": r"[^@\s]+@[^@\s]+\.[^@\s]+",
    "telefone brasileiro": r"(\(?\d{2}\)?\s?)?9?\d{4}-?\d{4}",
    "sigla de UF": r"AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO",
    "somente dígitos": r"\d+",
    "somente letras": r"[A-Za-zÀ-ÿ ]+",
}

# Quantificador aplicado a um grupo que já contém quantificador, como (a+)+ ou (a*)*: a
# forma clássica de expressão com tempo de execução explosivo.
_NESTED_QUANTIFIER = re.compile(r"\([^)]*[+*}][^)]*\)\s*[+*{]")


class RuleError(ValueError):
    """Regra mal definida ou incompatível com a coluna."""


@dataclass(frozen=True)
class Rule:
    """Uma regra de validação sobre uma coluna.

    Attributes:
        minimum, maximum: limites do intervalo (inclusivos). Em colunas de data, datas
            ISO (``2024-01-31``).
        allowed: valores permitidos, comparados ao texto sem espaços nas pontas.
        case_sensitive: se a lista de valores permitidos diferencia maiúsculas.
        pattern: expressão regular que o valor inteiro deve atender.
    """

    kind: RuleKind
    column: str
    severity: Severity = Severity.MEDIUM
    minimum: float | str | None = None
    maximum: float | str | None = None
    allowed: tuple[str, ...] = field(default_factory=tuple)
    case_sensitive: bool = False
    pattern: str | None = None

    @property
    def label(self) -> str:
        """Descrição curta, em português."""
        if self.kind is RuleKind.RANGE:
            low = "−∞" if self.minimum is None else _fmt(self.minimum)
            high = "+∞" if self.maximum is None else _fmt(self.maximum)
            return f"entre {low} e {high}"
        if self.kind is RuleKind.ALLOWED:
            shown = ", ".join(self.allowed[:5]) + (", …" if len(self.allowed) > 5 else "")
            return f"valores permitidos: {shown}"
        if self.kind is RuleKind.PATTERN:
            name = next((k for k, v in PRESET_PATTERNS.items() if v == self.pattern), None)
            return f"formato {name}" if name else f"formato /{self.pattern}/"
        if self.kind in (RuleKind.CPF, RuleKind.CNPJ, RuleKind.CEP):
            return f"{self.kind} estruturalmente válido"
        return str(self.kind)

    @property
    def suggestion(self) -> str:
        return SUGGESTIONS[self.kind]


def _fmt(value: float | str) -> str:
    if isinstance(value, str):
        try:
            return date.fromisoformat(value).strftime("%d/%m/%Y")
        except ValueError:
            return value
    text = f"{value:,.10g}" if not float(value).is_integer() else f"{int(value):,}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def check_rule(rule: Rule, schema: DatasetSchema) -> None:
    """Confere se a regra está bem definida e é compatível com a coluna.

    Raises:
        RuleError: com a explicação em português.
    """
    if rule.column not in schema.columns:
        raise RuleError(f"A coluna “{rule.column}” não existe na base.")
    kinds = APPLIES_TO[rule.kind]
    column_kind = schema[rule.column].kind
    if kinds is not None and column_kind not in kinds:
        accepted = ", ".join(str(k) for k in kinds)
        raise RuleError(
            f"A regra “{rule.kind}” se aplica a colunas do tipo {accepted}; "
            f"“{rule.column}” é do tipo {column_kind}."
        )
    if rule.kind is RuleKind.RANGE:
        if rule.minimum is None and rule.maximum is None:
            raise RuleError("Informe ao menos um limite do intervalo.")
        limits = [v for v in (rule.minimum, rule.maximum) if v is not None]
        if column_kind in TEMPORAL:
            try:
                parsed = [date.fromisoformat(str(v)) for v in limits]
            except ValueError as error:
                raise RuleError("Em colunas de data, os limites devem ser datas.") from error
        else:
            if not all(isinstance(v, int | float) for v in limits):
                raise RuleError("Em colunas numéricas, os limites devem ser números.")
            parsed = limits
        if len(parsed) == 2 and parsed[0] > parsed[1]:
            raise RuleError("O limite mínimo é maior que o máximo.")
    if rule.kind is RuleKind.ALLOWED:
        if not rule.allowed:
            raise RuleError("Informe ao menos um valor permitido.")
        if len(rule.allowed) > MAX_ALLOWED_VALUES:
            raise RuleError(f"Informe no máximo {MAX_ALLOWED_VALUES} valores permitidos.")
    if rule.kind is RuleKind.PATTERN:
        check_pattern(rule.pattern)


def check_pattern(pattern: str | None) -> None:
    """Recusa expressões vazias, longas, inválidas ou com quantificadores aninhados."""
    if not pattern:
        raise RuleError("Informe o formato (expressão regular).")
    if len(pattern) > MAX_PATTERN_LENGTH:
        raise RuleError(f"O formato deve ter no máximo {MAX_PATTERN_LENGTH} caracteres.")
    if _NESTED_QUANTIFIER.search(pattern):
        raise RuleError(
            "Formatos com repetição dentro de repetição, como (a+)+, não são aceitos: "
            "podem tornar a verificação extremamente lenta."
        )
    try:
        re.compile(pattern)
    except re.error as error:
        raise RuleError(f"Expressão regular inválida: {error.msg}.") from error


# --- Arquivo de regras (JSON) --------------------------------------------------------------


def rules_to_json(rules: list[Rule]) -> str:
    """Conjunto de regras em JSON, legível e reaplicável a outra base."""
    items = []
    for rule in rules:
        # Omite só os campos vazios (cuidado: 0 == False em Python, e 0 é um limite válido).
        item = {k: v for k, v in asdict(rule).items() if not (v is None or v is False or v == ())}
        item["kind"], item["severity"] = rule.kind.name, rule.severity.name
        if rule.allowed:
            item["allowed"] = list(rule.allowed)
        items.append(item)
    payload = {"formato": "alexweb-data-quality/regras", "versao": RULESET_VERSION, "regras": items}
    return json.dumps(payload, ensure_ascii=False, indent=2)


def rules_from_json(text: str) -> list[Rule]:
    """Lê um conjunto de regras salvo por ``rules_to_json``.

    Raises:
        RuleError: arquivo que não é um conjunto de regras válido.
    """
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise RuleError("O arquivo não é um JSON válido.") from error
    if not isinstance(payload, dict) or payload.get("formato") != "alexweb-data-quality/regras":
        raise RuleError("O arquivo não é um conjunto de regras do AlexWeb Data Quality.")
    items = payload.get("regras")
    if not isinstance(items, list) or len(items) > MAX_RULES:
        raise RuleError(f"O arquivo deve ter uma lista de até {MAX_RULES} regras.")
    rules = []
    for position, item in enumerate(items, start=1):
        try:
            rule = Rule(
                kind=RuleKind[item["kind"]],
                column=str(item["column"]),
                severity=Severity[item.get("severity", "MEDIUM")],
                minimum=_limit(item.get("minimum")),
                maximum=_limit(item.get("maximum")),
                allowed=tuple(str(v) for v in item.get("allowed", ())),
                case_sensitive=bool(item.get("case_sensitive", False)),
                pattern=item.get("pattern"),
            )
        except (KeyError, TypeError, AttributeError) as error:
            raise RuleError(
                f"A regra {position} do arquivo está incompleta ou inválida."
            ) from error
        if rule.kind is RuleKind.PATTERN:
            check_pattern(rule.pattern)
        rules.append(rule)
    return rules


def _limit(value: object) -> float | str | None:
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError("limite inválido")
    return value
