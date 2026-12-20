"""Estado da sessão do usuário.

A base importada fica apenas na memória da sessão do navegador. Nada é gravado em
disco e tudo é descartado quando a sessão termina.
"""

from dataclasses import replace
from datetime import date

import streamlit as st

from alexweb_core.ingestion import FileFormat, ImportResult
from alexweb_core.quality import QualityConfig, QualityReport, assess_quality
from alexweb_core.schema import DatasetSchema, NumberFormat, TypedDataset, convert, infer_schema
from alexweb_core.stats import (
    ColumnProfile,
    CorrelationMatrix,
    OutlierMethod,
    correlation_matrix,
    profile_column,
)
from alexweb_core.treatment import Operation, TreatmentResult, apply_operations, refresh_schema
from alexweb_core.validation import Rule, RuleResult, evaluate_rules

_DATASET_KEY = "dataset"
_SCHEMA_KEY = "schema"
_SCHEMA_VERSION_KEY = "schema_version"
_TYPED_KEY = "_typed_cache"
_PROFILES_KEY = "_profiles_cache"
_QUALITY_KEY = "_quality_cache"
_QUALITY_CONFIG_KEY = "quality_config"
_RULES_KEY = "validation_rules"
_RULE_RESULTS_KEY = "_rule_results_cache"
_THRESHOLDS_KEY = "outlier_thresholds"
_CORRELATION_KEY = "_correlation_cache"
_OPERATIONS_KEY = "treatment_operations"
_TREATMENT_KEY = "_treatment_cache"
_ORIGINAL_QUALITY_KEY = "_original_quality_cache"
_EXPORT_KEY = "_export_cache"
_CACHES = (
    _EXPORT_KEY,
    _TYPED_KEY,
    _PROFILES_KEY,
    _QUALITY_KEY,
    _RULE_RESULTS_KEY,
    _CORRELATION_KEY,
    _TREATMENT_KEY,
    _ORIGINAL_QUALITY_KEY,
)


def get_original_dataset() -> ImportResult | None:
    """Base como foi importada. Nunca é alterada pelo tratamento."""
    return st.session_state.get(_DATASET_KEY)


def get_dataset() -> ImportResult | None:
    """Base ativa: a original ou, quando há tratamento, o resultado das operações.

    Todas as análises usam esta base.
    """
    original = get_original_dataset()
    treatment = get_treatment()
    if original is None or treatment is None:
        return original
    return st.session_state[_TREATMENT_KEY][1][1]


def set_dataset(result: ImportResult) -> None:
    """Define a base usada por todas as análises; esquema e tratamento são descartados."""
    st.session_state[_DATASET_KEY] = result
    _forget_choices()
    _clear_schema()


def clear_dataset() -> None:
    """Remove a base ativa da sessão."""
    st.session_state.pop(_DATASET_KEY, None)
    _forget_choices()
    _clear_schema()


def _forget_choices() -> None:
    for key in (_QUALITY_CONFIG_KEY, _RULES_KEY, _OPERATIONS_KEY):
        st.session_state.pop(key, None)


def _invalidate() -> None:
    for key in _CACHES:
        st.session_state.pop(key, None)
    st.session_state[_SCHEMA_VERSION_KEY] = st.session_state.get(_SCHEMA_VERSION_KEY, 0) + 1


def _clear_schema() -> None:
    st.session_state.pop(_SCHEMA_KEY, None)
    _invalidate()


def preferred_number_format(dataset: ImportResult) -> NumberFormat:
    """Formato adotado quando os números admitem as duas leituras.

    Números lidos de células do Excel são gravados no padrão internacional (``1234.5``);
    em arquivos CSV brasileiros, o padrão mais provável é ``1.234,5``.
    """
    return NumberFormat.INTL if dataset.file_format is FileFormat.XLSX else NumberFormat.BR


def get_base_schema() -> DatasetSchema | None:
    """Esquema escolhido para a base, com as contagens da base original.

    Na primeira consulta, ele é inferido automaticamente a partir da base original.
    """
    original = get_original_dataset()
    if original is None:
        return None
    if _SCHEMA_KEY not in st.session_state:
        st.session_state[_SCHEMA_KEY] = infer_schema(
            original.data, preferred_number_format(original)
        )
    return st.session_state[_SCHEMA_KEY]


def get_schema() -> DatasetSchema | None:
    """Esquema da base ativa: o escolhido, com as contagens da base tratada se houver."""
    base = get_base_schema()
    if base is None or get_treatment() is None:
        return base
    return st.session_state[_TREATMENT_KEY][1][2]


def set_schema(schema: DatasetSchema) -> None:
    """Substitui o esquema (as contagens são recalculadas para a base original)."""
    original = get_original_dataset()
    if original is not None and get_operations():
        schema = refresh_schema(original.data, schema)
    st.session_state[_SCHEMA_KEY] = schema
    _invalidate()


# --- Tratamento ----------------------------------------------------------------------------


def get_operations() -> list[Operation]:
    """Operações de tratamento confirmadas pelo usuário, na ordem de aplicação."""
    return list(st.session_state.get(_OPERATIONS_KEY, ()))


def set_operations(operations: list[Operation]) -> None:
    """Substitui a lista de operações; todas as análises passam a usar o novo resultado."""
    st.session_state[_OPERATIONS_KEY] = tuple(operations)
    _invalidate()


def get_treatment() -> TreatmentResult | None:
    """Resultado do tratamento (``None`` sem operações), calculado uma vez por versão."""
    original, base, operations = get_original_dataset(), get_base_schema(), get_operations()
    if original is None or base is None or not operations:
        return None
    cached = st.session_state.get(_TREATMENT_KEY)
    if cached is None or cached[0] != schema_version():
        result = apply_operations(original.data, base, operations)
        dataset = replace(original, data=result.data)
        cached = (schema_version(), (result, dataset, refresh_schema(result.data, base)))
        st.session_state[_TREATMENT_KEY] = cached
    return cached[1][0]


def get_original_quality() -> QualityReport | None:
    """Avaliação da base original (com a mesma configuração e as mesmas regras), para a
    comparação antes e depois."""
    original, schema = get_original_dataset(), get_base_schema()
    if original is None or schema is None:
        return None
    config, rules, today = get_quality_config(), get_rules(), date.today()
    signature = (schema_version(), repr(config), repr(rules), today)
    cached = st.session_state.get(_ORIGINAL_QUALITY_KEY)
    if cached is None or cached[0] != signature:
        typed = convert(original.data, schema)
        results = evaluate_rules(rules, original.data, typed, schema, today) if rules else []
        outcomes = tuple(r.outcome() for r in results if r.error is None)
        report = assess_quality(original.data, schema, typed, config, outcomes)
        cached = (signature, report)
        st.session_state[_ORIGINAL_QUALITY_KEY] = cached
    return cached[1]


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


def get_quality_config() -> QualityConfig:
    """Colunas opcionais, chave e pesos escolhidos pelo usuário (padrão: nenhum)."""
    return st.session_state.get(_QUALITY_CONFIG_KEY, QualityConfig())


def set_quality_config(config: QualityConfig) -> None:
    st.session_state[_QUALITY_CONFIG_KEY] = config


def get_rules() -> list[Rule]:
    """Regras de validação definidas pelo usuário para a base ativa."""
    return list(st.session_state.get(_RULES_KEY, ()))


def set_rules(rules: list[Rule]) -> None:
    st.session_state[_RULES_KEY] = tuple(rules)


def get_rule_results() -> list[RuleResult]:
    """Resultado de cada regra (recalculado quando o esquema, as regras ou o dia mudam)."""
    dataset, schema, typed = get_dataset(), get_schema(), get_typed()
    rules = get_rules()
    if dataset is None or schema is None or typed is None or not rules:
        return []
    today = date.today()
    signature = (schema_version(), repr(rules), today)
    cached = st.session_state.get(_RULE_RESULTS_KEY)
    if cached is None or cached[0] != signature:
        cached = (signature, evaluate_rules(rules, dataset.data, typed, schema, today))
        st.session_state[_RULE_RESULTS_KEY] = cached
    return cached[1]


def get_quality() -> QualityReport | None:
    """Avaliação de qualidade da base ativa, com as regras do usuário (recalculada quando
    o esquema, a configuração ou as regras mudam)."""
    dataset, schema, typed = get_dataset(), get_schema(), get_typed()
    if dataset is None or schema is None or typed is None:
        return None
    config = get_quality_config()
    results = get_rule_results()
    outcomes = tuple(r.outcome() for r in results if r.error is None)
    signature = (schema_version(), repr(config), repr(get_rules()), date.today())
    cached = st.session_state.get(_QUALITY_KEY)
    if cached is None or cached[0] != signature:
        cached = (signature, assess_quality(dataset.data, schema, typed, config, outcomes))
        st.session_state[_QUALITY_KEY] = cached
    return cached[1]


def quantitative_columns() -> list[str]:
    """Colunas quantitativas com valores válidos, na ordem da base."""
    profiles = get_profiles() or {}
    return [name for name, p in profiles.items() if p.numeric is not None and p.n_valid > 0]


def get_outlier_thresholds() -> dict[OutlierMethod, float]:
    """Limiares escolhidos pelo usuário; os padrões são 1,5 (IQR), 3 (z) e 3,5 (MAD)."""
    defaults = {m: m.default_threshold for m in OutlierMethod}
    return {**defaults, **st.session_state.get(_THRESHOLDS_KEY, {})}


def set_outlier_thresholds(thresholds: dict[OutlierMethod, float]) -> None:
    st.session_state[_THRESHOLDS_KEY] = dict(thresholds)


def get_correlations(columns: tuple[str, ...]) -> CorrelationMatrix | None:
    """Matrizes de correlação das colunas escolhidas (recalculadas quando mudam)."""
    typed = get_typed()
    if typed is None or len(columns) < 2:
        return None
    signature = (schema_version(), columns)
    cached = st.session_state.get(_CORRELATION_KEY)
    if cached is None or cached[0] != signature:
        cached = (signature, correlation_matrix(typed.data[list(columns)]))
        st.session_state[_CORRELATION_KEY] = cached
    return cached[1]


def cached_export(key: tuple, build):
    """Arquivo gerado uma vez por versão da base e por opções (``build`` sem argumentos)."""
    signature = (schema_version(), key)
    cache = st.session_state.setdefault(_EXPORT_KEY, {})
    if signature not in cache:
        if len(cache) >= 6:  # poucos arquivos guardados: a memória da sessão é limitada
            cache.clear()
        cache[signature] = build()
    return cache[signature]


def has_export(key: tuple) -> bool:
    """Indica se o arquivo já foi gerado para a versão atual da base."""
    return (schema_version(), key) in st.session_state.get(_EXPORT_KEY, {})
