"""Versioned constants for industrial MLOps lifecycle governance."""

from __future__ import annotations

MLOPS_FRAMEWORK_VERSION = "1.0.0"
FEATURE_SCHEMA_VERSION = "industrial_failure_risk_v1"
MODEL_ARTEFACT_FORMAT = "linear_scoring_json_v1"
PROMOTION_POLICY_VERSION = "2026.12-m13-prespecified"

MODEL_ID_FAILURE_RISK = "failure_risk_logistic_v1"

LIFECYCLE_CANDIDATE = "candidate"
LIFECYCLE_APPROVED_DEMONSTRATION = "approved_demonstration"
LIFECYCLE_REJECTED = "rejected"
LIFECYCLE_ARCHIVED = "archived"

APPROVAL_KIND_DEMONSTRATION = "demonstration_approval"
APPROVAL_KIND_PRODUCTION = "production_deployment"
# Production deployment approval is not implemented in M13; registry rejects production promotions.

ALLOWED_LIFECYCLE_TRANSITIONS: dict[str, frozenset[str]] = {
    LIFECYCLE_CANDIDATE: frozenset({LIFECYCLE_APPROVED_DEMONSTRATION, LIFECYCLE_REJECTED}),
    LIFECYCLE_APPROVED_DEMONSTRATION: frozenset({LIFECYCLE_ARCHIVED}),
    LIFECYCLE_REJECTED: frozenset(),
    LIFECYCLE_ARCHIVED: frozenset(),
}

MIN_MONITORING_SAMPLES = 30
PSI_NUM_BINS = 10
PSI_ALERT_THRESHOLD = 0.25

DISCLAIMER_LOCAL_MLOPS = (
    "Local synthetic MLOps demonstration only; not Azure ML, MLflow, or production serving."
)
