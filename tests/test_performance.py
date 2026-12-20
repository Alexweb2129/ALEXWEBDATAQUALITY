"""Desempenho: o fluxo completo numa base de 20 mil registros cabe num limite folgado.

O limite (30 s) é cerca de dez vezes o tempo medido no desenvolvimento, para não falhar
em máquinas lentas de CI; serve para pegar regressões grosseiras (um laço linha a linha,
um cálculo quadrático). Os tempos de referência estão em docs/desempenho.md.
"""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "benchmark.py"
ROWS = 20_000
LIMIT_SECONDS = 30.0


def load_benchmark():
    spec = importlib.util.spec_from_file_location("benchmark", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_full_pipeline_within_generous_limit():
    timings = load_benchmark().run_stages(ROWS)
    names = [name for name, _ in timings]
    assert names[0] == "Importação (CSV)" and names[-1] == "Exportação CSV"
    total = sum(seconds for _, seconds in timings)
    assert total < LIMIT_SECONDS, timings
