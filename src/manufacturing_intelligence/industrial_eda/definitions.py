"""Versioned definitions for industrial EDA."""

from __future__ import annotations

EDA_FRAMEWORK_VERSION = "1.0.0"

EVIDENCE_HISTORICAL_SYNTHETIC = "historical_synthetic_portfolio"
EVIDENCE_SUPPLEMENTAL_SYNTHETIC = "supplemental_synthetic_assumption"
EVIDENCE_DERIVED_STATISTIC = "derived_statistic"
EVIDENCE_RETROSPECTIVE_LABEL = "retrospective_ground_truth"

MIN_INFERENTIAL_SAMPLE = 3
RECOMMENDED_INFERENTIAL_SAMPLE = 8
SHAPIRO_MAX_SAMPLE = 5000

OUTLIER_METHOD_IQR = "tukey_iqr_1.5"

DISCLAIMER_OBSERVATIONAL = (
    "Associational results are observational only; no causal manufacturing claims."
)
DISCLAIMER_SYNTHETIC = (
    "Synthetic portfolio data; findings illustrate analytical capability, not shop-floor validity."
)
