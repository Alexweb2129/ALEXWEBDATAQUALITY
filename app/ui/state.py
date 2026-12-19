"""Estado da sessão do usuário.

A base importada fica apenas na memória da sessão do navegador. Nada é gravado em
disco e tudo é descartado quando a sessão termina.
"""

import streamlit as st

from alexweb_core.ingestion import FileFormat, ImportResult
from alexweb_core.schema import DatasetSchema, NumberFormat, TypedDataset, convert, infer_schema
from alexweb_core.stats import ColumnProfile, profile_column

_DATASET_KEY = "dataset"
_SCHEMA_KEY = "schema"
_SCHEMA_VERSION_KEY = "schema_version"
_TYPED_KEY = "_typed_cache"
_PROFILES_KEY = "_profiles_cache"


def get_dataset() -> ImportResult | None:
    """Retorna a base ativa da sessão, se houver."""
    return st.session_state.get(_DATASET_KEY)


def set_dataset(result: ImportResult) -> None:
    """Define a base usada por todas as análises; o esquema anterior é descartado."""
    st.session_state[_DATASET_KEY] = result
    _clear_schema()


def clear_dataset() -> None:
    """Remove a base ativa da sessão."""
    st.session_state.pop(_DATASET_KEY, None)
    _clear_schema()


def _clear_schema() -> None:
    for key in (_SCHEMA_KEY, _TYPED_KEY, _PROFILES_KEY):
        st.session_state.pop(key, None)
    st.session_state[_SCHEMA_VERSION_KEY] = st.session_state.get(_SCHEMA_VERSION_KEY, 0) + 1


def preferred_number_format(dataset: ImportResult) -> NumberFormat:
    """Formato adotado quando os números admitem as duas leituras.

    Números lidos de células do Excel são gravados no padrão internacional (``1234.5``);
    em arquivos CSV brasileiros, o padrão mais provável é ``1.234,5``.
    """
    return NumberFormat.INTL if dataset.file_format is FileFormat.XLSX else NumberFormat.BR


def get_schema() -> DatasetSchema | None:
    """Esquema da base ativa; na primeira consulta, ele é inferido automaticamente."""
    dataset = get_dataset()
    if dataset is None:
        return None
    if _SCHEMA_KEY not in st.session_state:
        st.session_state[_SCHEMA_KEY] = infer_schema(dataset.data, preferred_number_format(dataset))
    return st.session_state[_SCHEMA_KEY]


def set_schema(schema: DatasetSchema) -> None:
    """Substitui o esquema da base ativa."""
    st.session_state[_SCHEMA_KEY] = schema
    st.session_state.pop(_TYPED_KEY, None)
    st.session_state.pop(_PROFILES_KEY, None)
    st.session_state[_SCHEMA_VERSION_KEY] = st.session_state.get(_SCHEMA_VERSION_KEY, 0) + 1


def reset_schema() -> None:
    """Descarta as alterações e volta à sugestão automática."""
    _clear_schema()


def schema_version() -> int:
    """Muda sempre que o esquema muda (usada para renovar componentes da tela)."""
    return st.session_state.get(_SCHEMA_VERSION_KEY, 0)


def get_typed() -> TypedDataset | None:
    """Base convertida de acordo com o esquema atual (calculada uma vez por versão)."""
    dataset, schema = get_dataset(), get_schema()
    if dataset is None or schema is None:
        return None
    cached = st.session_state.get(_TYPED_KEY)
    if cached is None or cached[0] != schema_version():
        cached = (schema_version(), convert(dataset.data, schema))
        st.session_state[_TYPED_KEY] = cached
    return cached[1]


def is_schema_confirmed() -> bool:
    """Indica se o usuário confirmou o esquema da base ativa."""
    schema = st.session_state.get(_SCHEMA_KEY)
    return schema is not None and schema.confirmed


def get_profiles() -> dict[str, ColumnProfile] | None:
    """Perfil estatístico de cada coluna (calculado uma vez por versão do esquema)."""
    schema, typed = get_schema(), get_typed()
    if schema is None or typed is None:
        return None
    cached = st.session_state.get(_PROFILES_KEY)
    if cached is None or cached[0] != schema_version():
        bad = typed.nonconforming_by_column
        profiles = {
            column.name: profile_column(typed.data[column.name], column, int(bad[column.name]))
            for column in schema
        }
        cached = (schema_version(), profiles)
        st.session_state[_PROFILES_KEY] = cached
    return cached[1]
