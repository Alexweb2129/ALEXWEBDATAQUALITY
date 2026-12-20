"""Mede o tempo de cada etapa do fluxo da aplicação em bases fictícias de vários tamanhos.

Uso, a partir da raiz do repositório:

    python scripts/benchmark.py                 # 10 mil, 50 mil e 150 mil registros
    python scripts/benchmark.py 20000 100000    # tamanhos escolhidos
    python scripts/benchmark.py --xlsx 50000    # inclui a exportação em Excel (lenta)

A base é a de vendas fictícias (``alexweb_core.datasets.sales_csv``), com os mesmos
problemas de qualidade da amostra embutida. Os resultados de referência estão em
``docs/desempenho.md``. Nenhum dado é gravado em disco.
"""

import argparse
import sys
import time
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from alexweb_core.datasets import sales_csv  # noqa: E402
from alexweb_core.export import ExportFormat, export_dataset  # noqa: E402
from alexweb_core.ingestion import load_file  # noqa: E402
from alexweb_core.quality import QualityConfig, assess_quality  # noqa: E402
from alexweb_core.schema import convert, infer_schema  # noqa: E402
from alexweb_core.stats import compare_methods, correlation_matrix, profile_column  # noqa: E402
from alexweb_core.treatment import (  # noqa: E402
    RemoveDuplicates,
    TrimSpaces,
    UnifyVariants,
    apply_operations,
)

DEFAULT_SIZES = (10_000, 50_000, 150_000)


def run_stages(rows: int, xlsx: bool = False) -> list[tuple[str, float]]:
    """Executa o fluxo completo e devolve o tempo, em segundos, de cada etapa."""
    timings: list[tuple[str, float]] = []

    def timed(name: str, step: Callable):
        start = time.perf_counter()
        result = step()
        timings.append((name, time.perf_counter() - start))
        return result

    content = sales_csv(rows)
    dataset = timed("Importação (CSV)", lambda: load_file("vendas.csv", content))
    data = dataset.data
    schema = timed("Inferência do esquema", lambda: infer_schema(data))
    typed = timed("Conversão de tipos", lambda: convert(data, schema))
    bad = typed.nonconforming_by_column
    timed(
        "Perfil estatístico",
        lambda: [profile_column(typed.data[c.name], c, int(bad[c.name])) for c in schema],
    )
    timed(
        "Qualidade (DQS)",
        lambda: assess_quality(data, schema, typed, QualityConfig()),
    )
    timed("Outliers (3 métodos)", lambda: compare_methods(typed.data["valor_total"]))
    numeric = typed.data[["quantidade", "preco_unitario", "valor_total"]]
    timed("Correlações", lambda: correlation_matrix(numeric))
    operations = [RemoveDuplicates(), TrimSpaces("uf"), UnifyVariants("canal")]
    treated = timed("Tratamento (3 operações)", lambda: apply_operations(data, schema, operations))
    treated_typed = convert(treated.data, schema)
    timed(
        "Exportação CSV",
        lambda: export_dataset(treated.data, treated_typed, schema, ExportFormat.CSV_BR),
    )
    if xlsx:
        timed(
            "Exportação XLSX",
            lambda: export_dataset(treated.data, treated_typed, schema, ExportFormat.XLSX),
        )
    return timings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sizes", nargs="*", type=int, default=DEFAULT_SIZES)
    parser.add_argument("--xlsx", action="store_true", help="inclui a exportação em Excel")
    args = parser.parse_args()
    for rows in args.sizes:
        timings = run_stages(rows, args.xlsx)
        print(f"\n{rows:,} registros".replace(",", "."))
        for name, seconds in timings:
            print(f"  {name:<28} {seconds:7.2f} s".replace(".", ","))
        total = sum(s for _, s in timings)
        print(f"  {'Total':<28} {total:7.2f} s".replace(".", ","))


if __name__ == "__main__":
    main()
