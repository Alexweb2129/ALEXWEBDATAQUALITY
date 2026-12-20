"""Operações de tratamento: cada uma transforma a base de texto e se descreve em português.

As operações trabalham sobre a **base de texto** (a mesma que sai da importação), para que
esquema, estatísticas, qualidade e regras sejam recalculados sobre o resultado. Elas são
imutáveis e determinísticas: aplicar a mesma lista de operações à mesma base original
produz sempre o mesmo resultado, o que torna o desfazer exato.

Valores calculados (média, mediana, moda) são fixados quando a operação é criada, para
que o histórico mostre exatamente o que foi gravado.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import ClassVar

import pandas as pd

from alexweb_core.quality import canonical_spelling
from alexweb_core.schema import DataKind, DatasetSchema, DateOrder, NumberFormat
from alexweb_core.schema.conversion import convert_column
from alexweb_core.schema.parsers import strip_unit
from alexweb_core.stats import quantile

NUMERIC_KINDS = (DataKind.INTEGER, DataKind.DECIMAL)
ORDERED_KINDS = (DataKind.INTEGER, DataKind.DECIMAL, DataKind.DATE, DataKind.DATETIME)
MAX_DECIMALS = 6


def _as_text(values: pd.Series) -> pd.Series:
    return values.astype("string")


def _require(data: pd.DataFrame, *columns: str) -> None:
    missing = [c for c in columns if c not in data.columns]
    if missing:
        raise ValueError("Coluna inexistente na base: " + ", ".join(missing))


def _typed(data: pd.DataFrame, schema: DatasetSchema, column: str):
    c = schema[column]
    return convert_column(data[column], c.kind, c.number_format, c.date_order)


class Operation:
    """Base das operações. Subclasses definem ``transform`` e ``describe``."""

    name: ClassVar[str] = ""
    imputes: ClassVar[bool] = False
    """Verdadeiro quando a operação preenche células ausentes (contadas como imputadas)."""

    def transform(self, data: pd.DataFrame, schema: DatasetSchema) -> pd.DataFrame:
        raise NotImplementedError

    def describe(self) -> str:
        raise NotImplementedError


# --- Registros -----------------------------------------------------------------------------


@dataclass(frozen=True)
class RemoveDuplicates(Operation):
    """Remove registros repetidos, mantendo a primeira ocorrência.

    Mesmo critério da dimensão Unicidade: sem chave, compara registros inteiros; com
    chave, só as colunas da chave, entre os registros com a chave completa. Registros
    totalmente vazios não são tocados.
    """

    key: tuple[str, ...] = ()
    name: ClassVar[str] = "Remover duplicados"

    def transform(self, data, schema):
        _require(data, *self.key)
        rows = data[~data.isna().all(axis=1)]
        if self.key:
            rows = rows[rows[list(self.key)].notna().all(axis=1)][list(self.key)]
        repeated = rows.index[rows.duplicated(keep="first")]
        return data.drop(index=repeated)

    def describe(self):
        if self.key:
            return "Remover registros com chave repetida (" + ", ".join(self.key) + ")"
        return "Remover registros duplicados"


class RowCondition(StrEnum):
    MISSING = "está ausente"
    NONCONFORMING = "não é conforme com o tipo"
    EQUALS = "é igual a"
    LESS = "é menor que"
    GREATER = "é maior que"

    @property
    def needs_value(self) -> bool:
        return self in (RowCondition.EQUALS, RowCondition.LESS, RowCondition.GREATER)


@dataclass(frozen=True)
class RemoveRows(Operation):
    """Remove os registros em que a coluna atende à condição."""

    column: str
    condition: RowCondition
    value: str | None = None
    name: ClassVar[str] = "Remover registros por condição"

    def transform(self, data, schema):
        _require(data, self.column)
        text = data[self.column]
        if self.condition is RowCondition.MISSING:
            mask = text.isna()
        elif self.condition is RowCondition.NONCONFORMING:
            mask = _typed(data, schema, self.column)[1]
        elif self.condition is RowCondition.EQUALS:
            mask = (text.str.strip() == (self.value or "").strip()).fillna(False)
        else:
            typed = _typed(data, schema, self.column)[0]
            limit = parse_value(self.value or "", schema, self.column)
            if self.condition is RowCondition.LESS:
                mask = (typed < limit).fillna(False)
            else:
                mask = (typed > limit).fillna(False)
        return data[~mask.astype(bool)]

    def describe(self):
        suffix = f" “{self.value}”" if self.condition.needs_value else ""
        return f"Remover registros em que {self.column} {self.condition}{suffix}"


def parse_value(text: str, schema: DatasetSchema, column: str):
    """Interpreta um valor digitado pelo usuário com o tipo e o formato da coluna."""
    c = schema[column]
    if c.kind not in ORDERED_KINDS:
        raise ValueError(
            f"A comparação “menor/maior que” exige coluna numérica ou de data ({column})."
        )
    typed, bad = convert_column(
        pd.Series([text.strip()], dtype="string"), c.kind, c.number_format, c.date_order
    )
    if bad.iloc[0] or pd.isna(typed.iloc[0]):
        raise ValueError(f"“{text}” não é compatível com o tipo da coluna {column} ({c.kind}).")
    return typed.iloc[0]


# --- Valores -------------------------------------------------------------------------------


@dataclass(frozen=True)
class MarkNonconformingMissing(Operation):
    """Torna ausentes os valores não conformes com o tipo da coluna.

    Útil antes de imputar: um texto como "abc" numa coluna numérica deixa de contar
    como preenchido e passa a ser tratado como ausente, de forma explícita.
    """

    column: str
    name: ClassVar[str] = "Marcar não conformes como ausentes"

    def transform(self, data, schema):
        _require(data, self.column)
        bad = _typed(data, schema, self.column)[1]
        result = data.copy()
        result.loc[bad, self.column] = pd.NA
        return result

    def describe(self):
        return f"Marcar como ausentes os valores não conformes de {self.column}"


class ImputationMethod(StrEnum):
    MEAN = "média"
    MEDIAN = "mediana"
    MODE = "moda"
    CONSTANT = "valor informado"


@dataclass(frozen=True)
class Impute(Operation):
    """Preenche as células ausentes da coluna com um valor fixo (já calculado)."""

    column: str
    method: ImputationMethod
    value: str
    name: ClassVar[str] = "Imputar ausentes"
    imputes: ClassVar[bool] = True

    def transform(self, data, schema):
        _require(data, self.column)
        result = data.copy()
        result[self.column] = _as_text(result[self.column].fillna(self.value))
        return result

    def describe(self):
        return f"Imputar ausentes de {self.column} com “{self.value}” ({self.method})"


@dataclass(frozen=True)
class TrimSpaces(Operation):
    """Remove espaços no início e no fim e reduz espaços repetidos a um só."""

    column: str
    name: ClassVar[str] = "Remover espaços extras"

    def transform(self, data, schema):
        _require(data, self.column)
        result = data.copy()
        cleaned = data[self.column].str.split().str.join(" ")
        result[self.column] = _as_text(cleaned.mask(cleaned == "", pd.NA))
        return result

    def describe(self):
        return f"Remover espaços extras de {self.column}"


@dataclass(frozen=True)
class UnifyVariants(Operation):
    """Substitui variantes de caixa, acento ou espaços pela grafia predominante.

    Usa o mesmo critério da dimensão Consistência: valores iguais sem acentos, caixa e
    espaços extras formam um grupo; vale a grafia mais frequente (empate: a primeira).
    """

    column: str
    name: ClassVar[str] = "Unificar variantes"

    def transform(self, data, schema):
        _require(data, self.column)
        result = data.copy()
        canonical = canonical_spelling(data[self.column])
        result.loc[canonical.index, self.column] = canonical
        result[self.column] = _as_text(result[self.column])
        return result

    def describe(self):
        return f"Unificar variantes de {self.column} pela grafia predominante"


class CaseMode(StrEnum):
    UPPER = "MAIÚSCULAS"
    LOWER = "minúsculas"
    TITLE = "Primeiras Maiúsculas"


@dataclass(frozen=True)
class ChangeCase(Operation):
    column: str
    mode: CaseMode
    name: ClassVar[str] = "Padronizar caixa"

    def transform(self, data, schema):
        _require(data, self.column)
        result = data.copy()
        text = data[self.column]
        changed = {
            CaseMode.UPPER: text.str.upper,
            CaseMode.LOWER: text.str.lower,
            CaseMode.TITLE: text.str.title,
        }[self.mode]()
        result[self.column] = _as_text(changed)
        return result

    def describe(self):
        return f"Padronizar {self.column} em {self.mode}"


@dataclass(frozen=True)
class ReplaceValue(Operation):
    """Substitui um valor exato (comparado sem espaços nas pontas) por outro.

    Um novo valor vazio torna as células ausentes.
    """

    column: str
    old: str
    new: str
    name: ClassVar[str] = "Substituir valor"

    def transform(self, data, schema):
        _require(data, self.column)
        result = data.copy()
        mask = (data[self.column].str.strip() == self.old.strip()).fillna(False)
        new = self.new.strip()
        result.loc[mask, self.column] = new if new else pd.NA
        result[self.column] = _as_text(result[self.column])
        return result

    def describe(self):
        target = f"“{self.new.strip()}”" if self.new.strip() else "ausente"
        return f"Substituir “{self.old.strip()}” por {target} em {self.column}"


@dataclass(frozen=True)
class StandardizeDates(Operation):
    """Reescreve as datas válidas de uma coluna de datas em um único formato.

    O formato é dd/mm/aaaa (ou mm/dd/aaaa, conforme a ordem do esquema). Datas
    inexistentes e textos não conformes ficam como estão.
    """

    column: str
    name: ClassVar[str] = "Padronizar formato de datas"

    def transform(self, data, schema):
        _require(data, self.column)
        c = schema[self.column]
        if c.kind is not DataKind.DATE:
            raise ValueError(f"A coluna {self.column} não é do tipo data.")
        typed, _ = _typed(data, schema, self.column)
        pattern = "%m/%d/%Y" if c.date_order is DateOrder.MDY else "%d/%m/%Y"
        result = data.copy()
        valid = typed.notna()
        result.loc[valid, self.column] = typed[valid].dt.strftime(pattern)
        result[self.column] = _as_text(result[self.column])
        return result

    def describe(self):
        return f"Padronizar o formato das datas de {self.column}"


# --- Valores de imputação ------------------------------------------------------------------


def decimals_in(values: pd.Series, number_format: NumberFormat | None) -> int:
    """Maior número de casas decimais escritas nos valores (até 6)."""
    separator = "," if number_format is NumberFormat.BR else "."
    best = 0
    for text in values.dropna().astype(str):
        number, _ = strip_unit(text)
        if separator in number and "e" not in number.lower():
            best = max(best, len(number.rsplit(separator, 1)[1]))
    return min(best, MAX_DECIMALS)


def format_number(value: float, number_format: NumberFormat | None, decimals: int) -> str:
    """Número no formato da coluna, sem separador de milhar, arredondado metade para cima."""
    step = Decimal(1).scaleb(-decimals)
    rounded = Decimal(repr(float(value))).quantize(step, rounding=ROUND_HALF_UP)
    text = f"{rounded:f}"
    if rounded == 0:
        text = text.lstrip("-")  # sem "-0"
    return text.replace(".", ",") if number_format is NumberFormat.BR else text


@dataclass(frozen=True)
class ImputationProposal:
    """Operação pronta para confirmação, com observações sobre o cálculo."""

    operation: Impute
    n_missing: int
    note: str | None = None


def propose_imputation(
    data: pd.DataFrame,
    schema: DatasetSchema,
    column: str,
    method: ImputationMethod,
    constant: str | None = None,
) -> ImputationProposal:
    """Calcula o valor de imputação da coluna; ``ValueError`` quando não é possível."""
    _require(data, column)
    c = schema[column]
    text = data[column]
    typed, bad = _typed(data, schema, column)
    n_missing = int(text.isna().sum())
    notes = []
    if int(bad.sum()):
        notes.append(
            f"{int(bad.sum())} valores não conformes ficaram fora do cálculo e continuam "
            "como estão (use “Marcar não conformes como ausentes” para incluí-los)."
        )

    if method in (ImputationMethod.MEAN, ImputationMethod.MEDIAN):
        if c.kind not in NUMERIC_KINDS:
            raise ValueError(f"Média e mediana exigem coluna numérica ({column} é {c.kind}).")
        x = typed.dropna().astype("float64")
        if x.empty:
            raise ValueError(f"A coluna {column} não tem valores válidos para o cálculo.")
        raw = float(x.mean()) if method is ImputationMethod.MEAN else quantile(x, 0.5)
        decimals = 0 if c.kind is DataKind.INTEGER else decimals_in(text[~bad], c.number_format)
        value = format_number(raw, c.number_format, decimals)
        exact = format_number(raw, c.number_format, MAX_DECIMALS).rstrip("0").rstrip(",.")
        if value != exact:
            notes.append(
                f"{method.capitalize()} = {exact}, arredondada para {value} "
                + (
                    "(coluna de inteiros)."
                    if decimals == 0
                    else f"({decimals} casas, como na coluna)."
                )
            )
        notes.append(f"Calculada sobre {len(x)} valores válidos.")
    elif method is ImputationMethod.MODE:
        valid = text[text.notna() & ~bad]
        if valid.empty:
            raise ValueError(f"A coluna {column} não tem valores válidos para o cálculo.")
        counts = valid.value_counts(sort=False)  # ordem da primeira ocorrência
        top = int(counts.max())
        if top == 1 and len(valid) > 1:
            raise ValueError(f"A coluna {column} não tem moda: nenhum valor se repete.")
        winners = counts[counts == top]
        value = str(winners.index[0])
        if len(winners) > 1:
            notes.append(
                f"{len(winners)} valores empatados ({top} vezes cada): vale o primeiro na base."
            )
    else:
        value = (constant or "").strip()
        if not value:
            raise ValueError("Informe o valor a imputar.")
        if c.kind is not DataKind.TEXT:
            _, check = convert_column(
                pd.Series([value], dtype="string"), c.kind, c.number_format, c.date_order
            )
            if check.iloc[0]:
                raise ValueError(
                    f"“{value}” não é compatível com o tipo da coluna {column} ({c.kind})."
                )
    return ImputationProposal(Impute(column, method, value), n_missing, " ".join(notes) or None)
