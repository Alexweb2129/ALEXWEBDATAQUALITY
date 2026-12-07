"""Interpretação de textos como números, datas e valores lógicos.

Todas as funções recebem uma série de **valores distintos** (texto) e devolvem uma série
com o mesmo índice: o valor interpretado ou ausente quando o texto não é compatível.
Trabalhar com valores distintos evita interpretar milhares de vezes o mesmo texto.
"""

import re

import pandas as pd

from alexweb_core.schema.models import DateOrder, NumberFormat

# --- Números -----------------------------------------------------------------------------

_SIGN = r"[+-]?"
_BR_NUMBER = re.compile(rf"^{_SIGN}(?:\d{{1,3}}(?:\.\d{{3}})+|\d+)(?:,\d+)?$")
_INTL_NUMBER = re.compile(rf"^{_SIGN}(?:\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.\d+)?(?:[eE][+-]?\d+)?$")
_CURRENCY = re.compile(r"^(?P<sign>[+-]?)\s*R\$\s*")
_LEADING_ZERO = re.compile(r"^0\d+$")


def strip_unit(text: str) -> tuple[str, str | None]:
    """Remove o símbolo ``R$`` (prefixo) ou ``%`` (sufixo) de um texto numérico."""
    value = text.strip()
    match = _CURRENCY.match(value)
    if match:
        return match.group("sign") + value[match.end() :], "R$"
    if value.endswith("%"):
        return value[:-1].rstrip(), "%"
    return value, None


def parse_number(text: str, fmt: NumberFormat) -> float | int | None:
    """Interpreta um número no formato indicado; ``None`` se o texto não for compatível.

    Inteiros são devolvidos como ``int`` (sem perda de precisão); os demais como ``float``.
    """
    value, _ = strip_unit(text)
    if fmt is NumberFormat.BR:
        if not _BR_NUMBER.match(value):
            return None
        normalized = value.replace(".", "").replace(",", ".")
    else:
        if not _INTL_NUMBER.match(value):
            return None
        normalized = value.replace(",", "")
    if re.fullmatch(r"[+-]?\d+", normalized):
        return int(normalized)
    return float(normalized)


def _strip_units(values: pd.Series) -> pd.Series:
    """Versão vetorizada de :func:`strip_unit` (devolve apenas o texto)."""
    result = values.str.strip()
    # A substituição por expressão regular é cara: só é aplicada onde há símbolo.
    has_symbol = result.str.contains("R$", regex=False) | result.str.endswith("%")
    has_symbol = has_symbol.fillna(False).to_numpy(dtype=bool)
    if has_symbol.any():
        subset = result[has_symbol]
        subset = subset.str.replace(r"^([+-]?)\s*R\$\s*", r"\1", regex=True)
        result.loc[has_symbol] = subset.str.replace(r"\s*%$", "", regex=True)
    return result


def parse_numbers(values: pd.Series, fmt: NumberFormat) -> pd.Series:
    """Interpreta uma série de textos como números (mesmas regras de :func:`parse_number`).

    A verificação do formato é vetorizada; inteiros são convertidos para ``int`` do Python,
    sem perda de precisão, e os demais para ``float``.
    """
    output: list[int | float | None] = [None] * len(values)
    clean = _strip_units(values.astype("string"))
    pattern = _BR_NUMBER if fmt is NumberFormat.BR else _INTL_NUMBER
    ok = clean.str.match(pattern).fillna(False).to_numpy(dtype=bool)
    if ok.any():
        selected = clean[ok]
        if fmt is NumberFormat.BR:
            selected = selected.str.replace(".", "", regex=False)
            selected = selected.str.replace(",", ".", regex=False)
        else:
            selected = selected.str.replace(",", "", regex=False)
        is_int = selected.str.fullmatch(r"[+-]?\d+").to_numpy(dtype=bool)
        floats = iter(pd.to_numeric(selected[~is_int]).astype(float).tolist())
        positions = ok.nonzero()[0]
        for position, text, integer in zip(positions, selected.tolist(), is_int, strict=True):
            output[position] = int(text) if integer else next(floats)
    return pd.Series(output, index=values.index, dtype=object)


def decimal_part_mask(values: pd.Series, fmt: NumberFormat) -> pd.Series:
    """Versão vetorizada de :func:`has_decimal_part`."""
    clean = _strip_units(values.astype("string"))
    pattern = r"," if fmt is NumberFormat.BR else r"[.eE]"
    return clean.str.contains(pattern, regex=True).fillna(False).astype(bool)


def has_decimal_part(text: str, fmt: NumberFormat) -> bool:
    """Indica se o texto numérico foi escrito com parte decimal ou expoente."""
    value, _ = strip_unit(text)
    if fmt is NumberFormat.BR:
        return "," in value
    return "." in value or "e" in value.lower()


def has_leading_zero(text: str) -> bool:
    """Texto formado só por dígitos e iniciado por zero (``007``, ``01310100``)."""
    return bool(_LEADING_ZERO.match(text.strip()))


# --- Datas ---------------------------------------------------------------------------------

_ISO_FORMATS = (
    "%Y-%m-%d",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%dT%H:%M:%S",
)
_ISO_SHAPE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?$")
_LOCAL_SHAPE = re.compile(r"^\d{1,2}([/.-])\d{1,2}\1\d{4}(?: \d{1,2}:\d{2}(?::\d{2})?)?$")
_DAY_MONTH = re.compile(r"^\s*(\d{1,2})[/.-](\d{1,2})[/.-]\d{4}\b")


def _local_formats(order: DateOrder) -> tuple[str, ...]:
    first, second = ("%d", "%m") if order is DateOrder.DMY else ("%m", "%d")
    formats = []
    for sep in ("/", "-", "."):
        base = f"{first}{sep}{second}{sep}%Y"
        formats += [base, f"{base} %H:%M", f"{base} %H:%M:%S"]
    return tuple(formats)


def date_order_evidence(values: pd.Series) -> tuple[bool, bool, bool]:
    """Examina datas no formato ``a/b/aaaa`` para descobrir a ordem dia/mês.

    Returns:
        (há datas nesse formato, algum ``a`` > 12 — só pode ser dia/mês/ano,
        algum ``b`` > 12 — só pode ser mês/dia/ano).
    """
    parts = values.str.extract(_DAY_MONTH).dropna().astype(int)
    if parts.empty:
        return False, False, False
    return True, bool((parts[0] > 12).any()), bool((parts[1] > 12).any())


def parse_dates(values: pd.Series, order: DateOrder) -> pd.Series:
    """Interpreta datas nos formatos ISO e local (dia/mês/ano ou mês/dia/ano).

    Datas inexistentes (como 31/02/2024) não são aceitas.
    """
    stripped = values.astype("string").str.strip()
    result = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    families = (
        (_ISO_SHAPE, _ISO_FORMATS),
        (_LOCAL_SHAPE, _local_formats(order)),
    )
    for shape, formats in families:
        # Só os textos com formato de data são enviados ao interpretador: evita tentar
        # dezenas de formatos em colunas que claramente não são datas.
        candidates = stripped.str.match(shape).fillna(False).to_numpy(dtype=bool)
        for fmt in formats:
            pending = candidates & result.isna().to_numpy()
            if not pending.any():
                break
            result.loc[pending] = pd.to_datetime(stripped[pending], format=fmt, errors="coerce")
    return result


# --- Valores lógicos ----------------------------------------------------------------------

BOOLEAN_PAIRS: tuple[tuple[frozenset[str], frozenset[str]], ...] = (
    (frozenset({"true"}), frozenset({"false"})),
    (frozenset({"verdadeiro"}), frozenset({"falso"})),
    (frozenset({"sim"}), frozenset({"não", "nao"})),
    (frozenset({"s"}), frozenset({"n"})),
    (frozenset({"yes"}), frozenset({"no"})),
    (frozenset({"y"}), frozenset({"n"})),
)


def boolean_family(values: pd.Series) -> int | None:
    """Índice do par de valores lógicos que cobre mais valores distintos (ou ``None``)."""
    folded = set(values.str.strip().str.casefold())
    best, best_hits = None, 0
    for index, (true_set, false_set) in enumerate(BOOLEAN_PAIRS):
        hits = len(folded & (true_set | false_set))
        if hits > best_hits:
            best, best_hits = index, hits
    return best


def parse_booleans(values: pd.Series, family: int) -> pd.Series:
    """Interpreta valores lógicos de acordo com o par indicado."""
    true_set, false_set = BOOLEAN_PAIRS[family]
    folded = values.str.strip().str.casefold()
    result = pd.Series(pd.NA, index=values.index, dtype="boolean")
    result[folded.isin(true_set)] = True
    result[folded.isin(false_set)] = False
    return result
