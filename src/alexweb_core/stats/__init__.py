"""Estatística descritiva, gráficos exploratórios, valores atípicos e correlações."""

from alexweb_core.stats.correlation import (
    MAX_MATRIX_COLUMNS,
    CorrelationMatrix,
    CorrelationMethod,
    PairStats,
    correlation_matrix,
    pair_stats,
)
from alexweb_core.stats.descriptive import (
    PERCENTILES,
    Measure,
    NumericSummary,
    describe_numeric,
    kurtosis_g2,
    quantile,
    skewness_g1,
)
from alexweb_core.stats.distribution import (
    INTEGER_BARS_RULE,
    BoxplotStats,
    Histogram,
    TimeCounts,
    boxplot_stats,
    histogram,
    time_counts,
)
from alexweb_core.stats.frequencies import OTHERS_LABEL, FrequencyTable, frequency_table
from alexweb_core.stats.outliers import (
    OutlierMethod,
    OutlierResult,
    check_threshold,
    compare_methods,
    detect_outliers,
    max_abs_zscore,
    outlier_overview,
)
from alexweb_core.stats.profile import ColumnProfile, TextSummary, profile_column

__all__ = [
    "MAX_MATRIX_COLUMNS",
    "CorrelationMatrix",
    "CorrelationMethod",
    "OutlierMethod",
    "OutlierResult",
    "PairStats",
    "check_threshold",
    "compare_methods",
    "correlation_matrix",
    "detect_outliers",
    "max_abs_zscore",
    "outlier_overview",
    "pair_stats",
    "INTEGER_BARS_RULE",
    "OTHERS_LABEL",
    "PERCENTILES",
    "BoxplotStats",
    "ColumnProfile",
    "FrequencyTable",
    "Histogram",
    "Measure",
    "NumericSummary",
    "TextSummary",
    "TimeCounts",
    "boxplot_stats",
    "describe_numeric",
    "frequency_table",
    "histogram",
    "kurtosis_g2",
    "profile_column",
    "quantile",
    "skewness_g1",
    "time_counts",
]
