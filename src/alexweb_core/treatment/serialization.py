"""Histórico do tratamento em JSON: para registro e para reaplicar em outra base.

Formato ``alexweb-data-quality/tratamento``, versão 1::

    {
      "formato": "alexweb-data-quality/tratamento",
      "versao": 1,
      "aplicativo": "1.0.0",
      "base": "vendas.csv",
      "gerado_em": "2026-12-20T10:00:00",
      "operacoes": [
        {"tipo": "remover_duplicados", "parametros": {"key": []},
         "descricao": "...", "efeito": {"registros_removidos": 3, ...}},
        ...
      ]
    }

Ao carregar, só ``tipo`` e ``parametros`` são usados; descrição e efeito são informativos
e recalculados quando as operações são reaplicadas.
"""

import dataclasses
import json
from datetime import datetime
from enum import Enum

from alexweb_core.treatment.engine import MAX_OPERATIONS, StepResult
from alexweb_core.treatment.operations import (
    CaseMode,
    ChangeCase,
    ImputationMethod,
    Impute,
    MarkNonconformingMissing,
    Operation,
    RemoveDuplicates,
    RemoveRows,
    ReplaceValue,
    RowCondition,
    StandardizeDates,
    TrimSpaces,
    UnifyVariants,
)

FORMAT = "alexweb-data-quality/tratamento"
VERSION = 1

OPERATION_TYPES: dict[str, type[Operation]] = {
    "remover_duplicados": RemoveDuplicates,
    "remover_registros": RemoveRows,
    "marcar_nao_conformes": MarkNonconformingMissing,
    "imputar": Impute,
    "remover_espacos": TrimSpaces,
    "unificar_variantes": UnifyVariants,
    "padronizar_caixa": ChangeCase,
    "substituir_valor": ReplaceValue,
    "padronizar_datas": StandardizeDates,
}
_TYPE_NAMES = {cls: name for name, cls in OPERATION_TYPES.items()}
_ENUMS = {"condition": RowCondition, "method": ImputationMethod, "mode": CaseMode}


class HistoryError(ValueError):
    """Arquivo de histórico inválido; a mensagem explica o motivo em português."""


def _parameters(operation: Operation) -> dict:
    result = {}
    for f in dataclasses.fields(operation):
        value = getattr(operation, f.name)
        if isinstance(value, Enum):
            value = value.value
        elif isinstance(value, tuple):
            value = list(value)
        result[f.name] = value
    return result


def operations_to_json(
    steps: list[StepResult] | tuple[StepResult, ...],
    file_name: str = "",
    app_version: str = "",
    generated_at: datetime | None = None,
) -> str:
    """Histórico com as operações, os parâmetros e o efeito de cada uma."""
    payload = {
        "formato": FORMAT,
        "versao": VERSION,
        "aplicativo": app_version,
        "base": file_name,
        "gerado_em": (generated_at or datetime.now()).isoformat(timespec="seconds"),
        "operacoes": [
            {
                "tipo": _TYPE_NAMES[type(step.operation)],
                "parametros": _parameters(step.operation),
                "descricao": step.operation.describe(),
                "efeito": {
                    "registros_removidos": step.rows_removed,
                    "celulas_alteradas": step.cells_changed,
                    "celulas_imputadas": step.cells_imputed,
                },
            }
            for step in steps
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _build(entry: object, position: int) -> Operation:
    where = f"operação {position}"
    if not isinstance(entry, dict) or entry.get("tipo") not in OPERATION_TYPES:
        raise HistoryError(f"Tipo de operação desconhecido na {where}.")
    cls = OPERATION_TYPES[entry["tipo"]]
    parameters = entry.get("parametros")
    if not isinstance(parameters, dict):
        raise HistoryError(f"Parâmetros ausentes na {where}.")
    names = {f.name for f in dataclasses.fields(cls)}
    if set(parameters) - names:
        raise HistoryError(f"Parâmetros inesperados na {where}: {sorted(set(parameters) - names)}.")
    values = {}
    for name, value in parameters.items():
        if name in _ENUMS:
            try:
                value = _ENUMS[name](value)
            except ValueError as error:
                raise HistoryError(f"Valor inválido para “{name}” na {where}.") from error
        elif name == "key":
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise HistoryError(f"A chave deve ser uma lista de colunas na {where}.")
            value = tuple(value)
        elif value is not None and not isinstance(value, str):
            raise HistoryError(f"“{name}” deve ser texto na {where}.")
        values[name] = value
    try:
        return cls(**values)
    except TypeError as error:
        raise HistoryError(f"Parâmetros incompletos na {where}.") from error


def operations_from_json(text: str) -> list[Operation]:
    """Lê um histórico e devolve as operações, na ordem; ``HistoryError`` se inválido."""
    try:
        payload = json.loads(text)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise HistoryError("O arquivo não é um JSON válido.") from error
    if not isinstance(payload, dict) or payload.get("formato") != FORMAT:
        raise HistoryError("O arquivo não é um histórico de tratamento do AlexWeb Data Quality.")
    if payload.get("versao") != VERSION:
        raise HistoryError(f"Versão de histórico não suportada: {payload.get('versao')}.")
    entries = payload.get("operacoes")
    if not isinstance(entries, list):
        raise HistoryError("O histórico não tem a lista de operações.")
    if len(entries) > MAX_OPERATIONS:
        raise HistoryError(f"O histórico tem mais de {MAX_OPERATIONS} operações.")
    return [_build(entry, i) for i, entry in enumerate(entries, start=1)]
