"""Estado da sessão do usuário.

A base importada fica apenas na memória da sessão do navegador. Nada é gravado em
disco e tudo é descartado quando a sessão termina.
"""

import streamlit as st

from alexweb_core.ingestion import ImportResult

_DATASET_KEY = "dataset"


def get_dataset() -> ImportResult | None:
    """Retorna a base ativa da sessão, se houver."""
    return st.session_state.get(_DATASET_KEY)


def set_dataset(result: ImportResult) -> None:
    """Define a base usada por todas as análises."""
    st.session_state[_DATASET_KEY] = result


def clear_dataset() -> None:
    """Remove a base ativa da sessão."""
    st.session_state.pop(_DATASET_KEY, None)
