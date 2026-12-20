"""Avaliação da qualidade dos dados e Data Quality Score (DQS)."""

from alexweb_core.quality.assessment import (
    Finding,
    QualityConfig,
    QualityReport,
    assess_quality,
)
from alexweb_core.quality.dimensions import (
    DATE_FORMAT,
    VARIANT,
    WHITESPACE,
    ConsistencyDetail,
    DimensionScore,
    RuleOutcome,
    UniquenessDetail,
    ValidityDetail,
    canonical_spelling,
    completeness,
    consistency,
    date_signature,
    fold,
    uniqueness,
    validity,
)
from alexweb_core.quality.missingness import MissingPatterns, missing_patterns
from alexweb_core.quality.score import (
    DEFAULT_WEIGHTS,
    DIMENSION_KEYS,
    METHODOLOGY_VERSION,
    QualityScore,
    display_score,
    quality_score,
)

__all__ = [
    "DATE_FORMAT",
    "DEFAULT_WEIGHTS",
    "DIMENSION_KEYS",
    "METHODOLOGY_VERSION",
    "VARIANT",
    "WHITESPACE",
    "ConsistencyDetail",
    "DimensionScore",
    "Finding",
    "MissingPatterns",
    "QualityConfig",
    "QualityReport",
    "QualityScore",
    "RuleOutcome",
    "UniquenessDetail",
    "ValidityDetail",
    "assess_quality",
    "canonical_spelling",
    "completeness",
    "consistency",
    "date_signature",
    "display_score",
    "fold",
    "missing_patterns",
    "quality_score",
    "uniqueness",
    "validity",
]
