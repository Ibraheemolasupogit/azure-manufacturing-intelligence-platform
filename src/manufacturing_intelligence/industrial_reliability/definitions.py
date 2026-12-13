"""Versioned constants for industrial reliability."""

from __future__ import annotations

RELIABILITY_FRAMEWORK_VERSION = "1.0.0"

MIN_COHORT_ASSETS_KM = 2
MIN_FAILURES_KM_MEDIAN = 1
MIN_COHORT_ASSETS_WEIBULL = 3
MIN_FAILURES_WEIBULL = 2
MIN_INDEPENDENT_ASSETS_RUL = 3

DEFAULT_CONFIDENCE_LEVEL = 0.95
DISCLAIMER_SYNTHETIC = "Synthetic fault-scenario data only; not calibrated industrial reliability."
DISCLAIMER_ORACLE_LABELS = (
    "M04 ground-truth failure times are retrospective oracle labels, not operational forecasts."
)
