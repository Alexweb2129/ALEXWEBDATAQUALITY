"""Padrões de ausência: onde e em que combinações os valores faltam.

O software descreve os padrões, mas **não identifica o mecanismo** de ausência (MCAR,
MAR ou MNAR): isso exige conhecimento de como os dados foram coletados.
"""

from dataclasses import dataclass

import pandas as pd

MAX_PATTERNS = 10


@dataclass(frozen=True)
class MissingPatterns:
    """Ausências por coluna e combinações de colunas ausentes no mesmo registro.

    Attributes:
        by_column: colunas ``coluna``, ``ausentes`` e ``percentual`` (0 a 1).
        patterns: colunas ``colunas`` (tupla), ``registros`` e ``percentual``, das
            combinações mais frequentes (até 10), sem o padrão "nada ausente".
        n_patterns: quantidade de combinações distintas com ao menos uma ausência.
    """

    by_column: pd.DataFrame
    complete_rows: int
    rows_with_missing: int
    patterns: pd.DataFrame
    n_patterns: int


def missing_patterns(data: pd.DataFrame) -> MissingPatterns:
    missing = data.isna()
    n = len(data)
    counts = missing.sum()
    by_column = pd.DataFrame(
        {
            "coluna": list(data.columns),
            "ausentes": counts.to_numpy(dtype="int64"),
            "percentual": (counts / n).to_numpy(dtype=float) if n else 0.0,
        }
    )
    with_missing = missing[missing.any(axis=1)]
    combos = with_missing.apply(lambda row: tuple(data.columns[row.to_numpy()]), axis=1)
    # Mais frequentes primeiro; empates na ordem em que aparecem.
    frequency = combos.value_counts(sort=False).sort_values(ascending=False, kind="stable")
    patterns = pd.DataFrame(
        {
            "colunas": list(frequency.index),
            "registros": frequency.to_numpy(dtype="int64"),
            "percentual": (frequency / n).to_numpy(dtype=float) if n else [],
        }
    ).head(MAX_PATTERNS)
    return MissingPatterns(
        by_column, n - len(with_missing), len(with_missing), patterns, len(frequency)
    )
