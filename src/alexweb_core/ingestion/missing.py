"""Identificação de valores ausentes na base importada."""

from collections.abc import Iterable

import pandas as pd

EMPTY_LABEL = "(vazio)"
"""Rótulo usado na contagem para células vazias ou formadas apenas por espaços."""


def apply_missing_tokens(
    data: pd.DataFrame,
    tokens: Iterable[str],
    whitespace_as_missing: bool = True,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Substitui por ``pd.NA`` as células que representam valores ausentes.

    A comparação com os tokens ignora espaços nas pontas e diferenças entre maiúsculas
    e minúsculas (``NULL``, ``null`` e ``Null`` são equivalentes).

    Args:
        data: base com colunas de texto.
        tokens: textos que representam ausência (por exemplo ``NA``, ``-``).
        whitespace_as_missing: se verdadeiro, células vazias ou só com espaços são
            ausentes; se falso, apenas células totalmente vazias são.

    Returns:
        A base com ``pd.NA`` nos ausentes (colunas ``string``) e a contagem de
        células por motivo. A chave ``"(vazio)"`` reúne células vazias, células só
        com espaços e células que já chegaram sem valor.
    """
    canonical: dict[str, str] = {}
    for token in tokens:
        cleaned = token.strip()
        if cleaned:
            canonical.setdefault(cleaned.casefold(), cleaned)

    result = data.astype("string")
    counts: dict[str, int] = {EMPTY_LABEL: 0} | {token: 0 for token in canonical.values()}

    for column in result.columns:
        series = result[column]
        stripped = series.str.strip()
        empty = series.isna() | (stripped == "" if whitespace_as_missing else series == "")
        folded = stripped.str.casefold()
        token_mask = folded.isin(list(canonical)) & ~empty

        counts[EMPTY_LABEL] += int(empty.sum())
        if token_mask.any():
            for key, total in folded[token_mask].value_counts().items():
                counts[canonical[key]] += int(total)
        result[column] = series.mask(empty | token_mask, pd.NA)

    return result, counts
