"""Aplicação das operações, histórico e comparação antes e depois.

O estado da base tratada é **base original + lista de operações** (ver
`docs/metodologia/tratamento.md`). A base original nunca é alterada: cada operação
recebe uma cópia e devolve uma nova base. Desfazer é reaplicar a lista sem a última
operação, por isso o resultado volta exatamente ao estado anterior.

O efeito de cada operação é medido comparando a base antes e depois dela: registros
removidos, células alteradas e células imputadas (preenchidas por imputação, contadas
até o fim do tratamento).
"""

from dataclasses import dataclass, field

import pandas as pd

from alexweb_core.quality import QualityReport
from alexweb_core.schema import DatasetSchema
from alexweb_core.schema.inference import evaluate_column
from alexweb_core.stats import describe_numeric
from alexweb_core.treatment.operations import Operation

MAX_EXAMPLES = 10
MAX_OPERATIONS = 100


@dataclass(frozen=True)
class StepResult:
    """Efeito de uma operação.

    Attributes:
        examples: até 10 células alteradas: ``registro`` (posição na base original,
            a partir de 1), ``coluna``, ``antes`` e ``depois``.
        removed: até 10 registros removidos (posição na base original, a partir de 1).
    """

    operation: Operation
    rows_before: int
    rows_removed: int
    cells_changed: int
    cells_imputed: int
    examples: pd.DataFrame = field(default_factory=pd.DataFrame)
    removed: tuple[int, ...] = ()

    @property
    def changed_anything(self) -> bool:
        return bool(self.rows_removed or self.cells_changed)


@dataclass(frozen=True)
class TreatmentResult:
    """Base tratada, efeito de cada operação e máscara das células imputadas."""

    data: pd.DataFrame
    steps: tuple[StepResult, ...]
    imputed: pd.DataFrame

    @property
    def n_imputed(self) -> int:
        return int(self.imputed.to_numpy().sum())

    @property
    def imputed_share(self) -> float:
        cells = self.data.size
        return self.n_imputed / cells if cells else 0.0


def _changed_cells(before: pd.DataFrame, after: pd.DataFrame) -> pd.DataFrame:
    """Máscara das células diferentes entre as duas bases, nos registros que restaram."""
    old = before.loc[after.index, after.columns]
    same = (old == after).fillna(False) | (old.isna() & after.isna())
    return ~same.astype(bool)


def apply_operation(
    data: pd.DataFrame, schema: DatasetSchema, operation: Operation
) -> tuple[pd.DataFrame, StepResult, pd.DataFrame]:
    """Aplica uma operação e mede o efeito.

    Returns:
        (base resultante, efeito, máscara das células preenchidas por imputação).
    """
    result = operation.transform(data.copy(), schema)
    changed = _changed_cells(data, result)
    filled = changed & data.loc[result.index].isna() if operation.imputes else changed & False
    removed = data.index.difference(result.index, sort=False)

    rows, cols = changed.to_numpy().nonzero()
    examples = pd.DataFrame(
        [
            {
                "registro": int(result.index[r]) + 1,
                "coluna": str(result.columns[c]),
                "antes": data.loc[result.index[r], result.columns[c]],
                "depois": result.iloc[r, c],
            }
            for r, c in zip(rows[:MAX_EXAMPLES], cols[:MAX_EXAMPLES], strict=True)
        ],
        columns=["registro", "coluna", "antes", "depois"],
    )
    step = StepResult(
        operation=operation,
        rows_before=len(data),
        rows_removed=len(removed),
        cells_changed=int(changed.to_numpy().sum()),
        cells_imputed=int(filled.to_numpy().sum()),
        examples=examples,
        removed=tuple(int(i) + 1 for i in removed[:MAX_EXAMPLES]),
    )
    return result, step, filled


def apply_operations(
    original: pd.DataFrame, schema: DatasetSchema, operations: list[Operation] | tuple
) -> TreatmentResult:
    """Aplica as operações em ordem, a partir de uma cópia da base original."""
    if len(operations) > MAX_OPERATIONS:
        raise ValueError(f"O tratamento aceita até {MAX_OPERATIONS} operações.")
    data = original.copy()
    imputed = pd.DataFrame(False, index=data.index, columns=data.columns)
    steps = []
    for operation in operations:
        data, step, filled = apply_operation(data, schema, operation)
        imputed = imputed.loc[data.index] | filled
        imputed &= data.notna()  # uma célula imputada que voltou a ser ausente deixa de contar
        steps.append(step)
    return TreatmentResult(data, tuple(steps), imputed.astype(bool))


def refresh_schema(data: pd.DataFrame, schema: DatasetSchema) -> DatasetSchema:
    """Esquema com as mesmas escolhas e as contagens recalculadas para a base tratada.

    Tipo, natureza, formatos, ordem das categorias e justificativas são mantidos; só a
    evidência (válidos, conformes, distintos e exemplos não conformes) é atualizada.
    """
    columns = {}
    for name, column in schema.columns.items():
        fresh = evaluate_column(
            data[name], name, column.kind, column.stat_kind, column.number_format,
            column.date_order, column.category_order,
        )  # fmt: skip
        columns[name] = column.with_changes(
            n_valid=fresh.n_valid,
            n_conforming=fresh.n_conforming,
            n_distinct=fresh.n_distinct,
            nonconforming_examples=fresh.nonconforming_examples,
        )
    return DatasetSchema(columns, confirmed=schema.confirmed)


# --- Antes e depois ------------------------------------------------------------------------


def compare_overview(before: pd.DataFrame, after: pd.DataFrame, n_imputed: int = 0) -> pd.DataFrame:
    """Registros, células ausentes e células imputadas: colunas ``medida``, ``antes``,
    ``depois``."""
    return pd.DataFrame(
        [
            {"medida": "Registros", "antes": len(before), "depois": len(after)},
            {
                "medida": "Células ausentes",
                "antes": int(before.isna().to_numpy().sum()),
                "depois": int(after.isna().to_numpy().sum()),
            },
            {"medida": "Células imputadas", "antes": 0, "depois": n_imputed},
        ]
    )


def compare_quality(before: QualityReport, after: QualityReport) -> pd.DataFrame:
    """DQS e notas das dimensões (0 a 100) antes e depois; ``None`` quando não avaliável."""

    def pct(value: float | None) -> float | None:
        return None if value is None else 100 * value

    rows = [
        {"medida": "Data Quality Score", "antes": before.score.value, "depois": after.score.value}
    ]
    for key, dimension in before.dimensions.items():
        rows.append(
            {
                "medida": dimension.name,
                "antes": pct(dimension.score),
                "depois": pct(after.dimensions[key].score),
            }
        )
    return pd.DataFrame(rows)


def compare_numeric(before: pd.DataFrame, after: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """n válido, média, mediana e desvio-padrão amostral de cada coluna, antes e depois.

    Recebe as bases **tipadas**. Colunas: ``coluna``, ``medida``, ``antes`` e ``depois``
    (``None`` quando a medida não se aplica).
    """
    rows = []
    for name in columns:
        a, b = describe_numeric(before[name]), describe_numeric(after[name])
        rows.append({"coluna": name, "medida": "n válido", "antes": a.n_valid, "depois": b.n_valid})
        for label, attr in (("Média", "mean"), ("Mediana", "median"), ("Desvio-padrão", "std")):
            rows.append(
                {
                    "coluna": name,
                    "medida": label,
                    "antes": getattr(a, attr).value,
                    "depois": getattr(b, attr).value,
                }
            )
    return pd.DataFrame(rows, columns=["coluna", "medida", "antes", "depois"])
