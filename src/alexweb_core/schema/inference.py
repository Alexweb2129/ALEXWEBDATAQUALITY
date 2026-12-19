"""Inferência do esquema de uma base importada como texto.

Para cada coluna, a inferência:

1. mede a proporção de valores compatíveis com cada tipo computacional (lógico, número,
   data) e escolhe o primeiro, nessa ordem, que atinge o limiar de conformidade (95%);
   abaixo disso a coluna permanece como texto;
2. protege identificadores: números com zeros à esquerda ou com tamanho fixo de 8 ou mais
   dígitos e padrões como CPF, CNPJ e CEP permanecem como texto;
3. sugere a natureza estatística a partir do tipo, da quantidade de valores distintos,
   do comprimento dos textos e do nome da coluna.

A inferência é uma **sugestão**: toda classificação pode ser alterada pelo usuário.
Os cálculos usam os valores distintos e suas frequências, não cada linha.
"""

import re
import unicodedata
from dataclasses import dataclass

import pandas as pd

from alexweb_core.config import CONFORMITY_THRESHOLD
from alexweb_core.schema.models import (
    ALLOWED_STAT_KINDS,
    ColumnSchema,
    DataKind,
    DatasetSchema,
    DateOrder,
    NumberFormat,
    StatKind,
)
from alexweb_core.schema.parsers import (
    boolean_family,
    date_order_evidence,
    decimal_part_mask,
    parse_booleans,
    parse_dates,
    parse_numbers,
)

IDENTIFIER_NAME_TOKENS = frozenset(
    {
        "id",
        "cod",
        "codigo",
        "cpf",
        "cnpj",
        "cep",
        "matricula",
        "telefone",
        "fone",
        "celular",
        "chave",
        "key",
        "uuid",
        "protocolo",
    }
)

IDENTIFIER_PATTERNS: dict[str, re.Pattern[str]] = {
    "CPF": re.compile(r"^\d{3}\.\d{3}\.\d{3}-\d{2}$"),
    "CNPJ": re.compile(r"^\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}$"),
    "CEP": re.compile(r"^\d{5}-\d{3}$"),
    "e-mail": re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
}

HIGH_UNIQUENESS = 0.9
MIN_ROWS_FOR_UNIQUENESS = 10
FREE_TEXT_MIN_WORDS = 3
FREE_TEXT_MIN_LENGTH = 30
MAX_EXAMPLES = 5


def _pct(value: float) -> str:
    if round(value * 100, 1).is_integer():
        return f"{value:.0%}"
    return f"{value:.1%}".replace(".", ",")


def _int(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def name_suggests_identifier(name: str) -> bool:
    """Verifica se o nome da coluna contém termos típicos de identificadores."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    tokens = set(re.split(r"[^a-z0-9]+", plain))
    return bool(tokens & IDENTIFIER_NAME_TOKENS)


# --- Perfil de valores distintos -------------------------------------------------------------


@dataclass(frozen=True)
class _Distinct:
    """Valores distintos de uma coluna e suas frequências."""

    values: pd.Series  # texto, índice 0..k-1
    counts: pd.Series  # inteiros, mesmo índice

    @classmethod
    def of(cls, series: pd.Series) -> "_Distinct":
        frequencies = series.dropna().astype("string").value_counts(sort=True)
        values = pd.Series(frequencies.index, dtype="string").reset_index(drop=True)
        counts = pd.Series(frequencies.to_numpy(), dtype="int64")
        return cls(values, counts)

    @property
    def n_valid(self) -> int:
        return int(self.counts.sum())

    @property
    def n_distinct(self) -> int:
        return len(self.values)

    def covered(self, mask: pd.Series) -> int:
        return int(self.counts[mask.to_numpy(dtype=bool)].sum())

    def examples(self, ok: pd.Series) -> tuple[str, ...]:
        bad = self.values[~ok.to_numpy(dtype=bool)]
        return tuple(bad.head(MAX_EXAMPLES).tolist())


# --- Avaliação de um tipo computacional --------------------------------------------------------


@dataclass(frozen=True)
class _KindEvaluation:
    kind: DataKind
    ok: pd.Series  # máscara sobre os valores distintos
    parsed: pd.Series
    number_format: NumberFormat | None = None
    date_order: DateOrder | None = None
    unit: str | None = None
    notes: tuple[str, ...] = ()
    ambiguous: bool = False


def _dominant_unit(values: pd.Series) -> str | None:
    """Símbolo (``R$`` ou ``%``) presente na maioria dos valores numéricos, se houver."""
    stripped = values.str.strip()
    currency = int(stripped.str.contains(r"^[+-]?\s*R\$", regex=True).sum())
    percent = int(stripped.str.endswith("%").sum())
    if max(currency, percent) * 2 <= len(values):
        return None
    return "R$" if currency >= percent else "%"


def _evaluate_number(
    distinct: _Distinct, fmt: NumberFormat, integer: bool | None = None
) -> _KindEvaluation:
    parsed = parse_numbers(distinct.values, fmt)
    ok = parsed.notna()
    if integer is None:
        integer = bool(ok.any()) and not decimal_part_mask(distinct.values[ok], fmt).any()
    if integer:
        ok = ok & parsed.map(lambda v: v is not None and float(v).is_integer())
    unit = _dominant_unit(distinct.values[ok.to_numpy(dtype=bool)])
    return _KindEvaluation(
        DataKind.INTEGER if integer else DataKind.DECIMAL,
        ok,
        parsed,
        number_format=fmt,
        unit=unit,
    )


def _choose_number_format(distinct: _Distinct, prefer: NumberFormat) -> _KindEvaluation:
    br = _evaluate_number(distinct, NumberFormat.BR)
    intl = _evaluate_number(distinct, NumberFormat.INTL)
    covered_br, covered_intl = distinct.covered(br.ok), distinct.covered(intl.ok)
    if covered_br != covered_intl:
        return br if covered_br > covered_intl else intl

    both = (br.ok & intl.ok).to_numpy(dtype=bool)
    differ = [float(a) != float(b) for a, b in zip(br.parsed[both], intl.parsed[both], strict=True)]
    chosen = br if prefer is NumberFormat.BR else intl
    if any(differ):
        example = distinct.values[both][differ.index(True)]
        note = (
            f"Formato numérico ambíguo: “{example}” pode ser lido no formato brasileiro ou "
            f"internacional. Adotado o formato {chosen.number_format}; confirme."
        )
        return _KindEvaluation(
            chosen.kind,
            chosen.ok,
            chosen.parsed,
            chosen.number_format,
            unit=chosen.unit,
            notes=(note,),
            ambiguous=True,
        )
    return chosen


def _evaluate_date(distinct: _Distinct, order: DateOrder | None = None) -> _KindEvaluation:
    notes: list[str] = []
    ambiguous = False
    if order is None:
        has_local, day_first_only, month_first_only = date_order_evidence(distinct.values)
        order = DateOrder.MDY if month_first_only and not day_first_only else DateOrder.DMY
        if has_local and not day_first_only and not month_first_only:
            ambiguous = True
            notes.append(
                "Datas ambíguas: nenhum valor permite distinguir dia/mês de mês/dia "
                "(por exemplo, 03/04/2024). Adotado dia/mês/ano; confirme."
            )
        elif day_first_only and month_first_only:
            notes.append(
                "Há datas que só fazem sentido como dia/mês e outras só como mês/dia. "
                "Adotado dia/mês/ano; as demais aparecem como não conformes."
            )
    parsed = parse_dates(distinct.values, order)
    ok = parsed.notna()
    valid = parsed[ok]
    has_time = bool(((valid.dt.hour != 0) | (valid.dt.minute != 0) | (valid.dt.second != 0)).any())
    return _KindEvaluation(
        DataKind.DATETIME if has_time else DataKind.DATE,
        ok,
        parsed,
        date_order=order,
        notes=tuple(notes),
        ambiguous=ambiguous,
    )


def _evaluate_boolean(distinct: _Distinct) -> _KindEvaluation | None:
    family = boolean_family(distinct.values)
    if family is None:
        return None
    parsed = parse_booleans(distinct.values, family)
    return _KindEvaluation(DataKind.BOOLEAN, parsed.notna(), parsed)


def _evaluate_text(distinct: _Distinct) -> _KindEvaluation:
    ok = pd.Series(True, index=distinct.values.index)
    return _KindEvaluation(DataKind.TEXT, ok, distinct.values)


def _evaluate(
    distinct: _Distinct,
    kind: DataKind,
    number_format: NumberFormat | None,
    date_order: DateOrder | None,
) -> _KindEvaluation:
    """Avalia a base sob um tipo escolhido pelo usuário."""
    if kind in (DataKind.INTEGER, DataKind.DECIMAL):
        return _evaluate_number(
            distinct, number_format or NumberFormat.BR, integer=kind is DataKind.INTEGER
        )
    if kind in (DataKind.DATE, DataKind.DATETIME):
        evaluation = _evaluate_date(distinct, date_order or DateOrder.DMY)
        return _KindEvaluation(
            kind, evaluation.ok, evaluation.parsed, date_order=evaluation.date_order
        )
    if kind is DataKind.BOOLEAN:
        evaluation = _evaluate_boolean(distinct)
        if evaluation is None:
            empty = pd.Series(False, index=distinct.values.index)
            return _KindEvaluation(DataKind.BOOLEAN, empty, empty)
        return evaluation
    return _evaluate_text(distinct)


# --- Identificadores ----------------------------------------------------------------------------


def _identifier_pattern(distinct: _Distinct) -> str | None:
    """Nome do padrão de identificador seguido por pelo menos 95% dos valores."""
    stripped = distinct.values.str.strip()
    for label, pattern in IDENTIFIER_PATTERNS.items():
        if distinct.covered(stripped.str.match(pattern)) >= CONFORMITY_THRESHOLD * distinct.n_valid:
            return label
    return None


def _numeric_code_reason(distinct: _Distinct, ok: pd.Series) -> str | None:
    """Motivo para manter números como texto: zeros à esquerda ou tamanho fixo longo."""
    texts = distinct.values[ok.to_numpy(dtype=bool)].str.strip()
    if texts.str.match(r"^0\d+$").any():
        return "há valores com zeros à esquerda, que seriam perdidos numa conversão numérica"
    if texts.str.fullmatch(r"\d+").all():
        lengths = texts.str.len().unique()
        if len(lengths) == 1 and lengths[0] >= 8:
            return f"todos os valores são códigos de {lengths[0]} dígitos"
    return None


# --- Natureza estatística ---------------------------------------------------------------------


def _classify(
    name: str, kind: DataKind, distinct: _Distinct, evaluation: _KindEvaluation
) -> tuple[StatKind, str]:
    """Sugere a natureza estatística e explica o motivo."""
    n_valid, n_distinct = distinct.n_valid, distinct.n_distinct
    uniqueness = n_distinct / n_valid
    unique_text = f"{_int(n_distinct)} valores distintos em {_int(n_valid)}"
    name_hint = name_suggests_identifier(name)

    if n_distinct == 1:
        return StatKind.CONSTANT, "todos os valores são iguais"
    if kind is DataKind.BOOLEAN:
        return StatKind.BINARY, "duas categorias"
    if kind in (DataKind.DATE, DataKind.DATETIME):
        return StatKind.TEMPORAL, "variável temporal"

    if kind is DataKind.INTEGER:
        numbers = evaluation.parsed[evaluation.ok.to_numpy(dtype=bool)].astype(float)
        if name_hint and uniqueness >= HIGH_UNIQUENESS:
            return StatKind.IDENTIFIER, f"o nome sugere um identificador e há {unique_text}"
        if (
            n_valid >= MIN_ROWS_FOR_UNIQUENESS
            and n_distinct == n_valid
            and numbers.max() - numbers.min() + 1 == n_distinct
            and (numbers.is_monotonic_increasing or numbers.is_monotonic_decreasing)
        ):
            # Exige ordem: uma permutação embaralhada (ex.: x do quarteto de Anscombe)
            # costuma ser uma medida, não a numeração das linhas.
            return StatKind.IDENTIFIER, "sequência ordenada de inteiros consecutivos, sem repetição"
        if n_distinct == 2 and numbers.max() - numbers.min() == 1:
            # Dois códigos vizinhos (0/1, 1/2) indicam categorias; valores distantes
            # (ex.: 8 e 19) continuam sendo quantidades.
            return StatKind.BINARY, "apenas dois valores distintos e vizinhos"
        if name_hint:
            return StatKind.NOMINAL, f"códigos numéricos que representam categorias ({unique_text})"
        return StatKind.DISCRETE, f"quantidades inteiras ({unique_text})"

    if kind is DataKind.DECIMAL:
        return StatKind.CONTINUOUS, "medida em escala contínua"

    # Texto
    pattern = _identifier_pattern(distinct)
    if pattern:
        return StatKind.IDENTIFIER, f"os valores seguem o padrão de {pattern}"
    if n_distinct == 2:
        return StatKind.BINARY, "apenas duas categorias"
    texts = distinct.values.str.strip()
    mean_words = texts.str.split().str.len().mean()
    mean_length = texts.str.len().mean()
    long_text = mean_words >= FREE_TEXT_MIN_WORDS or mean_length >= FREE_TEXT_MIN_LENGTH
    if n_valid >= MIN_ROWS_FOR_UNIQUENESS and uniqueness >= HIGH_UNIQUENESS:
        if long_text:
            return StatKind.FREE_TEXT, f"textos longos e quase todos distintos ({unique_text})"
        return StatKind.IDENTIFIER, f"rótulos quase todos distintos ({unique_text})"
    if name_hint and uniqueness >= HIGH_UNIQUENESS:
        return StatKind.IDENTIFIER, f"o nome sugere um identificador e há {unique_text}"
    if mean_length >= 2 * FREE_TEXT_MIN_LENGTH:
        return StatKind.FREE_TEXT, "textos longos"
    return StatKind.NOMINAL, f"categorias ({unique_text})"


# --- Montagem do resultado ------------------------------------------------------------------


def _kind_reason(distinct: _Distinct, evaluation: _KindEvaluation) -> str:
    rate = _pct(distinct.covered(evaluation.ok) / distinct.n_valid)
    kind = evaluation.kind
    if kind in (DataKind.INTEGER, DataKind.DECIMAL):
        noun = "números inteiros" if kind is DataKind.INTEGER else "números decimais"
        details = []
        if distinct.values.str.contains(r"[.,]", regex=True).any():
            details.append(
                "formato brasileiro, 1.234,56"
                if evaluation.number_format is NumberFormat.BR
                else "formato internacional, 1,234.56"
            )
        if evaluation.unit:
            details.append(f"com o símbolo {evaluation.unit}")
        suffix = f" ({'; '.join(details)})" if details else ""
        return f"{rate} dos valores são {noun}{suffix}"
    if kind in (DataKind.DATE, DataKind.DATETIME):
        noun = "datas" if kind is DataKind.DATE else "datas com hora"
        return f"{rate} dos valores são {noun} válidas ({evaluation.date_order})"
    if kind is DataKind.BOOLEAN:
        return f"{rate} dos valores são lógicos (verdadeiro/falso)"
    return "texto"


def _build(
    name: str,
    distinct: _Distinct,
    evaluation: _KindEvaluation,
    stat_kind: StatKind,
    reason: str,
    notes: tuple[str, ...] = (),
    **extra,
) -> ColumnSchema:
    if evaluation.unit == "%":
        notes = (*notes, "Percentuais mantidos na escala de 0 a 100 (12,5% → 12,5).")
    return ColumnSchema(
        name=name,
        kind=evaluation.kind,
        stat_kind=stat_kind,
        n_valid=distinct.n_valid,
        n_conforming=distinct.covered(evaluation.ok),
        n_distinct=distinct.n_distinct,
        number_format=evaluation.number_format,
        date_order=evaluation.date_order,
        nonconforming_examples=distinct.examples(evaluation.ok),
        reason=reason[:1].upper() + reason[1:] + ".",
        notes=evaluation.notes + notes,
        ambiguous=evaluation.ambiguous,
        unit=evaluation.unit,
        **extra,
    )


def infer_column(
    series: pd.Series, name: str, prefer: NumberFormat = NumberFormat.BR
) -> ColumnSchema:
    """Infere o tipo computacional e a natureza estatística de uma coluna de texto.

    Args:
        series: valores da coluna (texto, com ``pd.NA`` nos ausentes).
        name: nome da coluna (usado como indício de identificadores).
        prefer: formato numérico adotado quando os valores admitem as duas leituras.
    """
    distinct = _Distinct.of(series)
    if distinct.n_valid == 0:
        return ColumnSchema(
            name, DataKind.TEXT, StatKind.EMPTY, 0, 0, 0, reason="Todos os valores estão ausentes."
        )

    threshold = CONFORMITY_THRESHOLD * distinct.n_valid
    # Os tipos são avaliados em ordem e a avaliação para no primeiro que atinge o limiar.
    candidates: list[_KindEvaluation] = []
    chosen = None
    for evaluate in (
        _evaluate_boolean,
        lambda d: _choose_number_format(d, prefer),
        _evaluate_date,
    ):
        evaluation = evaluate(distinct)
        if evaluation is None:
            continue
        candidates.append(evaluation)
        if distinct.covered(evaluation.ok) >= threshold:
            chosen = evaluation
            break
    notes: tuple[str, ...] = ()

    if chosen is not None and chosen.kind in (DataKind.INTEGER, DataKind.DECIMAL):
        code_reason = _numeric_code_reason(distinct, chosen.ok)
        if code_reason or _identifier_pattern(distinct):
            text = _evaluate_text(distinct)
            reason = f"mantida como texto: {code_reason or 'padrão de identificador'}"
            return _build(name, distinct, text, StatKind.IDENTIFIER, reason)

    if chosen is None:
        chosen = _evaluate_text(distinct)
        partial = max(candidates, key=lambda c: distinct.covered(c.ok))
        share = distinct.covered(partial.ok) / distinct.n_valid
        if share >= 0.5:
            notes = (
                f"{_pct(share)} dos valores são do tipo {partial.kind}, abaixo do limiar de "
                f"{_pct(CONFORMITY_THRESHOLD)}. A coluna foi mantida como texto; altere o tipo "
                "se os demais valores forem erros.",
            )
            # Coluna mista: a natureza fica neutra até o usuário revisar o tipo.
            reason = (
                f"valores mistos: {_pct(share)} são do tipo {partial.kind}; "
                "classificada como categorias até a revisão"
            )
            return _build(name, distinct, chosen, StatKind.NOMINAL, reason, notes)

    stat_kind, stat_reason = _classify(name, chosen.kind, distinct, chosen)
    kind_reason = _kind_reason(distinct, chosen)
    reason = stat_reason if chosen.kind is DataKind.TEXT else f"{kind_reason}; {stat_reason}"
    return _build(name, distinct, chosen, stat_kind, reason, notes)


def evaluate_column(
    series: pd.Series,
    name: str,
    kind: DataKind,
    stat_kind: StatKind | None = None,
    number_format: NumberFormat | None = None,
    date_order: DateOrder | None = None,
    category_order: tuple[str, ...] | None = None,
) -> ColumnSchema:
    """Recalcula o esquema de uma coluna com escolhas do usuário.

    A conformidade é medida para o tipo escolhido. Se a natureza estatística não for
    informada ou não for compatível com o tipo, adota-se a sugerida automaticamente.
    """
    distinct = _Distinct.of(series)
    if distinct.n_valid == 0:
        return ColumnSchema(
            name,
            kind,
            StatKind.EMPTY,
            0,
            0,
            0,
            reason="Todos os valores estão ausentes.",
            user_defined=True,
        )
    evaluation = _evaluate(distinct, kind, number_format, date_order)
    suggested, stat_reason = _classify(name, kind, distinct, evaluation)
    notes: tuple[str, ...] = ()
    if stat_kind is not None and stat_kind not in ALLOWED_STAT_KINDS[kind]:
        notes = (f"A natureza “{stat_kind}” não é compatível com o tipo “{kind}”.",)
        stat_kind = None
    final_stat = stat_kind or suggested
    reason = "Definido pelo usuário"
    if kind is not DataKind.TEXT:
        reason += f"; {_kind_reason(distinct, evaluation)}"
    if final_stat is StatKind.ORDINAL and not category_order:
        notes = (*notes, "Variável ordinal: informe a ordem das categorias.")
    return _build(
        name,
        distinct,
        evaluation,
        final_stat,
        reason,
        notes,
        category_order=category_order if final_stat is StatKind.ORDINAL else None,
        user_defined=True,
    )


def infer_schema(data: pd.DataFrame, prefer: NumberFormat = NumberFormat.BR) -> DatasetSchema:
    """Infere o esquema de todas as colunas de uma base importada."""
    return DatasetSchema({name: infer_column(data[name], name, prefer) for name in data.columns})
