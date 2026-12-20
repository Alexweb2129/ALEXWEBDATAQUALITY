"""As quatro dimensões de qualidade do DQS: completude, unicidade, consistência e validade.

Cada dimensão é uma proporção ``1 − afetados / avaliados``. Quando não há nada a avaliar
(denominador zero), a dimensão é **não avaliável**: não vale 0 nem 100 e o motivo é
informado. Metodologia completa em ``docs/metodologia/dqs.md``.
"""

import re
import unicodedata
from dataclasses import dataclass, field

import pandas as pd

from alexweb_core.schema import DataKind, DatasetSchema


@dataclass(frozen=True)
class DimensionScore:
    """Nota de uma dimensão (0 a 1) com numerador e denominador.

    Attributes:
        affected: células ou registros com problema (numerador).
        evaluated: células ou registros avaliados (denominador).
        reason: motivo quando a dimensão não é avaliável.
    """

    key: str
    name: str
    affected: int
    evaluated: int
    unit: str  # "células" ou "registros"
    reason: str | None = None

    @property
    def evaluable(self) -> bool:
        return self.evaluated > 0

    @property
    def score(self) -> float | None:
        if not self.evaluable:
            return None
        return 1 - self.affected / self.evaluated


def _not_evaluable(key: str, name: str, unit: str, reason: str) -> DimensionScore:
    return DimensionScore(key, name, 0, 0, unit, reason)


# --- Completude ----------------------------------------------------------------------------


def completeness(data: pd.DataFrame, optional_columns: tuple[str, ...] = ()) -> DimensionScore:
    """C = 1 − ausentes / (registros × colunas esperadas).

    Colunas marcadas como opcionais ficam fora do denominador (a ausência é aceitável).
    """
    expected = [c for c in data.columns if c not in optional_columns]
    cells = len(data) * len(expected)
    if cells == 0:
        reason = "a base não tem registros" if len(data) == 0 else "nenhuma coluna esperada"
        return _not_evaluable("completude", "Completude", "células", reason)
    missing = int(data[expected].isna().to_numpy().sum())
    return DimensionScore("completude", "Completude", missing, cells, "células")


# --- Unicidade -----------------------------------------------------------------------------


@dataclass(frozen=True)
class UniquenessDetail:
    """Registros repetidos.

    Attributes:
        key: colunas da chave (vazio: o registro inteiro é comparado).
        repeated: índices dos registros que repetem um anterior (contam no numerador).
        involved: índices de todos os registros dos grupos repetidos (para exibição).
        excluded: registros fora da avaliação (totalmente vazios ou com chave incompleta).
    """

    key: tuple[str, ...]
    repeated: pd.Index
    involved: pd.Index
    groups: int
    excluded: int


def uniqueness(
    data: pd.DataFrame, key: tuple[str, ...] = ()
) -> tuple[DimensionScore, UniquenessDetail]:
    """U = 1 − repetições / registros avaliados.

    Sem chave, compara registros inteiros; três registros iguais contam 2 repetições.
    Com chave, compara só as colunas da chave, entre os registros com a chave completa.
    Registros totalmente vazios são problema de completude e ficam fora.
    """
    rows = data[~data.isna().all(axis=1)]
    if key:
        rows = rows[rows[list(key)].notna().all(axis=1)][list(key)]
    excluded = len(data) - len(rows)
    repeated = rows.index[rows.duplicated(keep="first")]
    involved_mask = rows.duplicated(keep=False)
    groups = int(rows[involved_mask].drop_duplicates().shape[0])
    detail = UniquenessDetail(key, repeated, rows.index[involved_mask], groups, excluded)
    if rows.empty:
        if len(data) == 0:
            reason = "a base não tem registros"
        elif key:
            reason = "nenhum registro com a chave preenchida"
        else:
            reason = "todos os registros estão vazios"
        return _not_evaluable("unicidade", "Unicidade", "registros", reason), detail
    score = DimensionScore("unicidade", "Unicidade", len(repeated), len(rows), "registros")
    return score, detail


# --- Consistência --------------------------------------------------------------------------

WHITESPACE = "espaços extras"
VARIANT = "variante de caixa ou acento"
DATE_FORMAT = "formato de data diferente do predominante"

TEXT_KINDS = (DataKind.TEXT,)
DATE_KINDS = (DataKind.DATE, DataKind.DATETIME)
MAX_EXAMPLES = 10


@dataclass(frozen=True)
class ConsistencyDetail:
    """Inconsistências por célula e por verificação.

    Attributes:
        flags: máscara (registros × colunas) das células com ao menos uma inconsistência.
        counts: colunas ``coluna``, ``verificacao`` e ``celulas``.
        examples: colunas ``coluna``, ``verificacao``, ``valor``, ``predominante`` e
            ``ocorrencias`` (até 10 por coluna e verificação).
        checked_columns: colunas em que ao menos uma verificação se aplica.
    """

    flags: pd.DataFrame
    counts: pd.DataFrame
    examples: pd.DataFrame
    checked_columns: tuple[str, ...]


def fold(text: str) -> str:
    """Forma de comparação: sem acentos, sem diferença de caixa e de espaços."""
    plain = unicodedata.normalize("NFKD", text)
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    return " ".join(plain.casefold().split())


def has_extra_spaces(text: str) -> bool:
    """Espaços no início ou no fim, ou dois espaços seguidos."""
    return text != text.strip() or "  " in text


def date_signature(text: str) -> str:
    """Forma de uma data: grupos de 4 dígitos viram AAAA e os demais, N.

    ``01/03/2024`` e ``1/3/2024`` → ``N/N/AAAA``; ``2024-03-01`` → ``AAAA-N-N``.
    """
    compact = " ".join(text.split())
    return re.sub(r"\d+", lambda m: "AAAA" if len(m.group()) == 4 else "N", compact)


def _predominant(frame: pd.DataFrame) -> pd.Series:
    """Para cada grupo, a forma mais frequente; empate: a que aparece antes.

    Recebe um DataFrame com ``grupo`` e ``forma`` na ordem dos registros.
    """
    stats = frame.groupby(["grupo", "forma"], sort=False).size().rename("n").reset_index()
    stats["ordem"] = range(len(stats))  # groupby(sort=False) preserva a primeira ocorrência
    best = stats.sort_values(["grupo", "n", "ordem"], ascending=[True, False, True])
    return best.drop_duplicates("grupo").set_index("grupo")["forma"]


def _minority(forms: pd.Series, groups: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Marca as células cuja forma difere da predominante do seu grupo."""
    frame = pd.DataFrame({"grupo": groups, "forma": forms})
    canonical = frame["grupo"].map(_predominant(frame))
    return frame["forma"] != canonical, canonical


def canonical_spelling(values: pd.Series) -> pd.Series:
    """Grafia predominante de cada valor de texto, pelo mesmo critério da consistência.

    Os valores são comparados sem acentos, caixa e espaços extras; cada um recebe a forma
    (sem espaços extras) mais frequente do seu grupo, e no empate a que aparece primeiro.
    """
    values = values.dropna().astype(str)
    spaced_out = values.map(lambda text: " ".join(text.split()))
    return _minority(spaced_out, values.map(fold))[1]


def _examples(
    column: str, check: str, values: pd.Series, mask: pd.Series, canonical: pd.Series
) -> pd.DataFrame:
    rows = pd.DataFrame({"valor": values[mask], "predominante": canonical[mask]})
    counted = rows.value_counts().rename("ocorrencias").reset_index().head(MAX_EXAMPLES)
    return counted.assign(coluna=column, verificacao=check)


def consistency(
    data: pd.DataFrame, schema: DatasetSchema
) -> tuple[DimensionScore, ConsistencyDetail]:
    """K = 1 − células com ao menos uma inconsistência / células verificadas.

    Verificações automáticas (sem regras do usuário):

    - colunas de texto: espaços extras e variantes de caixa ou acento de um mesmo valor
      (a grafia mais frequente é a predominante; empate: a que aparece primeiro);
    - colunas de data: formato diferente do predominante na coluna.

    Uma célula com mais de uma inconsistência conta uma vez.
    """
    flags = pd.DataFrame(False, index=data.index, columns=data.columns)
    counts, examples, checked = [], [], []
    for column in data.columns:
        kind = schema[column].kind
        if kind not in TEXT_KINDS + DATE_KINDS:
            continue
        checked.append(column)
        values = data[column].dropna().astype(str)
        if values.empty:
            continue
        checks: dict[str, pd.Series] = {}
        if kind in TEXT_KINDS:
            checks[WHITESPACE] = values.map(has_extra_spaces)
            # Espaços extras têm verificação própria: a variante compara o texto sem eles.
            spaced_out = values.map(lambda text: " ".join(text.split()))
            variant, canonical = _minority(spaced_out, values.map(fold))
            checks[VARIANT] = variant
            examples.append(_examples(column, VARIANT, spaced_out, variant, canonical))
            spaced = checks[WHITESPACE]
            examples.append(_examples(column, WHITESPACE, values, spaced, values.str.strip()))
        else:
            shapes = values.map(date_signature)
            other, canonical = _minority(shapes, pd.Series("", index=values.index))
            checks[DATE_FORMAT] = other
            examples.append(_examples(column, DATE_FORMAT, values, other, canonical))
        for check, mask in checks.items():
            counts.append({"coluna": column, "verificacao": check, "celulas": int(mask.sum())})
            flags.loc[mask[mask].index, column] = True

    evaluated = int(data[checked].notna().to_numpy().sum()) if checked else 0
    counts_frame = pd.DataFrame(counts, columns=["coluna", "verificacao", "celulas"])
    example_columns = ["coluna", "verificacao", "valor", "predominante", "ocorrencias"]
    examples_frame = (
        pd.concat(examples, ignore_index=True)[example_columns]
        if examples
        else pd.DataFrame(columns=example_columns)
    )
    detail = ConsistencyDetail(flags, counts_frame, examples_frame, tuple(checked))
    if evaluated == 0:
        reason = (
            "não há colunas de texto ou de data"
            if not checked
            else "as colunas de texto e de data estão vazias"
        )
        return _not_evaluable("consistencia", "Consistência", "células", reason), detail
    affected = int(flags.to_numpy().sum())
    return DimensionScore("consistencia", "Consistência", affected, evaluated, "células"), detail


# --- Validade ------------------------------------------------------------------------------


@dataclass(frozen=True)
class RuleOutcome:
    """Resultado de uma regra de validação sobre uma coluna.

    Attributes:
        violated: máscara dos registros que não atendem à regra.
        critical: severidade alta (gera alerta; não altera a nota).
    """

    name: str
    column: str
    violated: pd.Series
    critical: bool = False


@dataclass(frozen=True)
class ValidityDetail:
    """Células não conformes por coluna e por regra."""

    by_column: pd.DataFrame  # coluna, tipo, nao_conformes
    by_rule: pd.DataFrame  # regra, coluna, ocorrencias, critica
    flags: pd.DataFrame = field(repr=False)


def validity(
    data: pd.DataFrame,
    schema: DatasetSchema,
    nonconforming: pd.DataFrame,
    rules: tuple[RuleOutcome, ...] = (),
) -> tuple[DimensionScore, ValidityDetail]:
    """V = 1 − células que violam ao menos uma regra / células preenchidas.

    O tipo do esquema é uma regra que vale para toda célula preenchida; por isso o
    denominador é o total de células preenchidas. Regras sobrepostas não contam a mesma
    célula duas vezes; as ocorrências de cada regra são informadas à parte.
    """
    filled = data.notna()
    flags = nonconforming.reindex_like(filled).fillna(False).astype(bool) & filled
    by_rule = []
    for rule in rules:
        violated = rule.violated.reindex(data.index).fillna(False).astype(bool)
        violated &= filled[rule.column]
        flags[rule.column] |= violated
        by_rule.append(
            {
                "regra": rule.name,
                "coluna": rule.column,
                "ocorrencias": int(violated.sum()),
                "critica": rule.critical,
            }
        )
    by_column = pd.DataFrame(
        {
            "coluna": list(data.columns),
            "tipo": [str(schema[c].kind) for c in data.columns],
            "nao_conformes": [int(nonconforming[c].sum()) for c in data.columns],
        }
    )
    detail = ValidityDetail(
        by_column,
        pd.DataFrame(by_rule, columns=["regra", "coluna", "ocorrencias", "critica"]),
        flags,
    )
    evaluated = int(filled.to_numpy().sum())
    if evaluated == 0:
        reason = "a base não tem registros" if len(data) == 0 else "nenhuma célula preenchida"
        return _not_evaluable("validade", "Validade", "células", reason), detail
    affected = int(flags.to_numpy().sum())
    return DimensionScore("validade", "Validade", affected, evaluated, "células"), detail
