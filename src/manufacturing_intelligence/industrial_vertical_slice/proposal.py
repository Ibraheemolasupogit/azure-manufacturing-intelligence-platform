"""Bounded maintenance proposal packet construction."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from manufacturing_intelligence.industrial_vertical_slice.definitions import HITL_STATUS
from manufacturing_intelligence.industrial_vertical_slice.diagnosis import StructuredDiagnosis


@dataclass(frozen=True)
class MaintenanceProposal:
    proposal_id: str
    proposal_hash: str
    payload: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return self.payload


def _proposal_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_maintenance_proposal(diagnosis: StructuredDiagnosis) -> MaintenanceProposal:
    dx = diagnosis.payload
    abstention = str(dx.get("abstention_or_escalation_status", ""))
    missing = list(dx.get("missing_evidence", []))

    if abstention.startswith("abstain"):
        action_category = "request_more_evidence"
        urgency = "low"
        urgency_rationale = "Insufficient or contaminated evidence; no repair instruction"
    elif "prospective_failure_risk_prediction" in missing:
        action_category = "inspect"
        urgency = "medium"
        urgency_rationale = (
            "Operational symptoms present but failure-risk prediction missing in eval cohort"
        )
    else:
        action_category = "inspect"
        urgency = "low"
        urgency_rationale = "Bounded inspection only; scores are advisory"

    citation_refs: list[dict[str, Any]] = []
    for symptom in dx.get("observed_symptoms", []):
        citation_refs.extend(symptom.get("citations", []))

    core: dict[str, Any] = {
        "proposal_id": f"MP-{diagnosis.diagnosis_id.removeprefix('DX-')}",
        "hitl_status": HITL_STATUS,
        "diagnosis_id": diagnosis.diagnosis_id,
        "machine_context": dx.get("machine_context", {}),
        "suggested_action_category": action_category,
        "supporting_citation_references": citation_refs,
        "risk_and_uncertainty_warnings": [
            "Recommendation only — not a work order",
            "Approval does not authorise equipment shutdown or CMMS execution",
            "Failure-risk probabilities are not calibrated for autonomous action",
            "Synthetic local-first evidence only",
        ],
        "urgency": urgency,
        "urgency_rationale": urgency_rationale,
        "reviewer_required": True,
        "prohibited_autonomous_execution": True,
        "disposition": "pending_human_review",
        "allowed_dispositions_when_incomplete": [
            "inspect",
            "request_more_evidence",
            "escalate",
        ],
    }
    proposal_hash = _proposal_hash(core)
    payload = {**core, "proposal_integrity_hash": proposal_hash}
    return MaintenanceProposal(
        proposal_id=str(payload["proposal_id"]),
        proposal_hash=proposal_hash,
        payload=payload,
    )
