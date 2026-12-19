"""Regras sugeridas a partir do esquema e dos valores. O usuário escolhe quais adotar.

As sugestões nunca são aplicadas automaticamente: uma regra expressa um conhecimento
sobre o negócio (uma data pode legitimamente estar no futuro, como um vencimento).
"""

import re
import unicodedata
from dataclasses import dataclass

import pandas as pd

from alexweb_core.quality import fold
from alexweb_core.schema import DataKind, DatasetSchema, StatKind
from alexweb_core.validation.rules import NUMERIC, TEMPORAL, Rule, RuleKind, Severity

MATCH_THRESHOLD = 0.95
MAX_CATEGORIES = 20

_DOCUMENT_SHAPES = {
    RuleKind.CPF: re.compile(r"^\d{3}\.?\d{3}\.?\d{3}-?\d{2}$"),
    RuleKind.CNPJ: re.compile(r"^[0-9A-Z]{2}\.?[0-9A-Z]{3}\.?[0-9A-Z]{3}/?[0-9A-Z]{4}-?\d{2}$"),
    RuleKind.CEP: re.compile(r"^\d{5}-?\d{3}$"),
}
_DOCUMENT_NAMES = {RuleKind.CPF: "cpf", RuleKind.CNPJ: "cnpj", RuleKind.CEP: "cep"}
_NON_NEGATIVE_NAMES = {
    "quantidade", "qtd", "qtde", "preco", "valor", "total", "idade", "peso", "altura",
    "estoque", "custo", "saldo_estoque", "area", "volume", "salario",
}  # fmt: skip
_FUTURE_NAMES = {"vencimento", "previsao", "prazo", "validade", "agendamento", "entrega"}


@dataclass(frozen=True)
class Suggestion:
    rule: Rule
    reason: str


def _tokens(name: str) -> set[str]:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return set(re.split(r"[^a-z0-9]+", plain)) - {""}


def suggest_rules(data: pd.DataFrame, schema: DatasetSchema) -> list[Suggestion]:
    """Sugere regras com base no tipo, no nome e na forma dos valores de cada coluna."""
    found = []
    for column in schema:
        name, tokens = column.name, _tokens(column.name)
        values = data[name].dropna().astype(str).str.strip()
        if values.empty:
            continue
        if column.kind is DataKind.TEXT:
            for kind, shape in _DOCUMENT_SHAPES.items():
                share = values.str.upper().str.match(shape).mean()
                if share >= MATCH_THRESHOLD or (_DOCUMENT_NAMES[kind] in tokens and share > 0.5):
                    reason = f"{share:.0%} dos valores têm a forma de {kind}".replace(".", ",")
                    found.append(Suggestion(Rule(RuleKind(kind), name, Severity.HIGH), reason))
                    break
            else:
                if column.stat_kind in (StatKind.NOMINAL, StatKind.ORDINAL, StatKind.BINARY):
                    # Uma grafia por grupo (a mais frequente): variantes como "SITE" e
                    # "site" são problema de consistência, não categorias distintas.
                    groups = values.map(fold)
                    counts = pd.DataFrame({"g": groups, "v": values}).value_counts()
                    predominant = counts.reset_index().drop_duplicates("g")
                    categories = column.category_order or tuple(predominant["v"])
                    distinct = len(predominant)
                    if 1 < distinct <= MAX_CATEGORIES and len(values) >= 2 * distinct:
                        found.append(
                            Suggestion(
                                Rule(RuleKind.ALLOWED, name, allowed=tuple(categories)),
                                f"{distinct} categorias distintas; revise a lista antes de "
                                "adotar (ela parte dos valores atuais)",
                            )
                        )
        elif column.kind in NUMERIC and tokens & _NON_NEGATIVE_NAMES:
            found.append(
                Suggestion(
                    Rule(RuleKind.NON_NEGATIVE, name),
                    "o nome indica uma quantidade ou um valor que não deveria ser negativo",
                )
            )
        elif column.kind in TEMPORAL and not tokens & _FUTURE_NAMES:
            found.append(
                Suggestion(
                    Rule(RuleKind.NOT_FUTURE, name),
                    "registros de fatos ocorridos não têm data futura (não sugerida para "
                    "vencimentos e previsões)",
                )
            )
    return found
