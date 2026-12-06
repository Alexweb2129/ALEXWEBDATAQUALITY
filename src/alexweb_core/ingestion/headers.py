"""Normalização dos nomes de colunas lidos do cabeçalho."""

from collections.abc import Sequence

from alexweb_core.ingestion.models import ImportNotice


def _preview(items: list[str], limit: int = 5) -> str:
    shown = ", ".join(items[:limit])
    return shown + (f" e mais {len(items) - limit}" if len(items) > limit else "")


def normalize_headers(raw: Sequence[object]) -> tuple[list[str], list[ImportNotice]]:
    """Gera nomes de colunas únicos e não vazios a partir do cabeçalho original.

    Regras:
    - espaços no início e no fim do nome são removidos;
    - colunas sem nome recebem ``coluna_<posição>`` (posição começando em 1);
    - nomes repetidos recebem o sufixo ``_2``, ``_3``... na ordem em que aparecem.

    Cada alteração gera um aviso, para que o usuário saiba exatamente o que mudou.
    """
    names: list[str] = []
    seen: set[str] = set()
    unnamed: list[str] = []
    renamed: list[str] = []
    stripped = 0

    for position, value in enumerate(raw, start=1):
        original = "" if value is None else str(value)
        name = original.strip()
        if name != original and name:
            stripped += 1
        if not name:
            name = f"coluna_{position}"
            unnamed.append(name)
        if name in seen:
            suffix = 2
            while f"{name}_{suffix}" in seen:
                suffix += 1
            renamed.append(f"{name} → {name}_{suffix}")
            name = f"{name}_{suffix}"
        seen.add(name)
        names.append(name)

    notices: list[ImportNotice] = []
    if unnamed:
        notices.append(
            ImportNotice(
                "colunas_sem_nome",
                f"{len(unnamed)} coluna(s) sem nome receberam nomes automáticos: {_preview(unnamed)}.",
            )
        )
    if renamed:
        notices.append(
            ImportNotice(
                "colunas_duplicadas",
                f"{len(renamed)} nome(s) de coluna repetido(s) foram renomeados: {_preview(renamed)}.",
            )
        )
    if stripped:
        notices.append(
            ImportNotice(
                "espacos_no_cabecalho",
                f"Espaços no início ou no fim foram removidos do nome de {stripped} coluna(s).",
            )
        )
    return names, notices
