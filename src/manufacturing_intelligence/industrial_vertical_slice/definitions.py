"""Release 1 industrial intelligence vertical slice definitions."""

from __future__ import annotations

VERTICAL_SLICE_FRAMEWORK_VERSION = "1.0.0"
EVIDENCE_CONTRACT_VERSION = "industrial_vertical_slice_evidence.v1"
CAPABILITY_STATUS = "simulated_grounding_v1"
HITL_STATUS = "local_gate_v1"

APPEND_ONLY_ARTEFACTS = frozenset({"human_review_ledger"})

KNOWN_SOURCE_PIPELINES = frozenset(
    {
        "synthetic_fault_generation",
        "industrial_anomaly",
        "manufacturing_kpi",
        "industrial_failure_risk",
        "industrial_vertical_slice",
    }
)

STATEMENT_CLASSES = frozenset({"OBSERVED", "MODEL-INFERRED", "RULE-ASSISTED", "UNKNOWN"})

VALIDITY_STATUSES = frozenset(
    {"valid", "partial", "missing", "excluded", "advisory_low_confidence"}
)

REVIEW_DECISIONS = frozenset({"approve", "deny", "edit"})

SIMULATED_REVIEWER_ID = "simulated-ci-reviewer-v1"
