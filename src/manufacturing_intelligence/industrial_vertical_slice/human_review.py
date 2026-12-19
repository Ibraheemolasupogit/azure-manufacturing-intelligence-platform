"""Local human-in-the-loop gate (local_gate_v1)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.industrial_vertical_slice.definitions import (
    HITL_STATUS,
    REVIEW_DECISIONS,
    SIMULATED_REVIEWER_ID,
)
from manufacturing_intelligence.industrial_vertical_slice.proposal import MaintenanceProposal


@dataclass(frozen=True)
class ReviewDecisionRecord:
    decision_id: str
    payload: dict[str, Any]


def proposal_content_hash(proposal: MaintenanceProposal) -> str:
    core = {k: v for k, v in proposal.payload.items() if k != "proposal_integrity_hash"}
    return hashlib.sha256(
        json.dumps(core, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _decision_id(proposal_id: str, reviewer_id: str, decision: str, timestamp: str) -> str:
    raw = f"{proposal_id}|{reviewer_id}|{decision}|{timestamp}"
    return f"HR-{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:20]}"


def append_review_decision(
    ledger_path: Path,
    *,
    proposal: MaintenanceProposal,
    reviewer_id: str,
    decision: str,
    reason: str,
    edited_proposal_content: dict[str, Any] | None = None,
    simulated: bool = False,
) -> ReviewDecisionRecord:
    if not reviewer_id.strip():
        raise DataContractError("Reviewer identity is required")
    if decision not in REVIEW_DECISIONS:
        raise DataContractError(f"Unsupported decision: {decision}")
    if proposal.proposal_hash != proposal.payload.get("proposal_integrity_hash"):
        raise DataContractError("Proposal integrity hash mismatch")
    expected_hash = proposal_content_hash(proposal)
    if expected_hash != proposal.proposal_hash:
        raise DataContractError("Proposal hash does not match content (stale or tampered)")

    if decision == "edit" and not edited_proposal_content:
        raise DataContractError("Edited proposal content required for edit decision")

    executed_at = datetime.now(tz=UTC).isoformat()
    reviewer = reviewer_id
    if simulated:
        reviewer = SIMULATED_REVIEWER_ID

    record = {
        "hitl_status": HITL_STATUS,
        "decision_id": _decision_id(proposal.proposal_id, reviewer, decision, executed_at),
        "proposal_id": proposal.proposal_id,
        "proposal_hash": proposal.proposal_hash,
        "reviewer_id": reviewer,
        "simulated_reviewer": simulated,
        "decision": decision,
        "decision_timestamp_utc": executed_at,
        "decision_reason": reason,
        "approval_is_not_execution_authorisation": True,
        "original_proposal_provenance": {
            "diagnosis_id": proposal.payload.get("diagnosis_id"),
            "proposal_integrity_hash": proposal.proposal_hash,
        },
    }
    if edited_proposal_content is not None:
        record["edited_proposal"] = edited_proposal_content
        record["edit_rationale"] = reason

    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    prior = _load_ledger(ledger_path)
    for existing in prior:
        if existing.get("proposal_id") != proposal.proposal_id:
            continue
        if existing.get("proposal_hash") != proposal.proposal_hash:
            continue
        if existing.get("decision") != decision:
            raise DataContractError(
                "Duplicate conflicting decision for same proposal hash — append-only ledger"
            )
        raise DataContractError("Identical decision already recorded (replay rejected)")

    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")

    return ReviewDecisionRecord(decision_id=str(record["decision_id"]), payload=record)


def _load_ledger(ledger_path: Path) -> list[dict[str, Any]]:
    if not ledger_path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def load_review_ledger(ledger_path: Path) -> list[dict[str, Any]]:
    return _load_ledger(ledger_path)


def ledger_has_review_decisions(ledger_path: Path) -> bool:
    """True when the append-only ledger contains at least one review decision."""
    return bool(_load_ledger(ledger_path))


def validate_review_ledger(
    ledger_path: Path,
    *,
    proposal_path: Path,
    require_simulated_label: bool = False,
) -> None:
    if not proposal_path.is_file():
        raise DataContractError(f"Missing proposal for ledger validation: {proposal_path}")
    proposal_payload = json.loads(proposal_path.read_text(encoding="utf-8"))
    current_hash = str(proposal_payload.get("proposal_integrity_hash", ""))
    if not current_hash:
        raise DataContractError("Proposal missing proposal_integrity_hash")

    entries = _load_ledger(ledger_path)
    if not entries:
        return

    seen: set[tuple[str, str, str]] = set()
    for entry in entries:
        if entry.get("hitl_status") != HITL_STATUS:
            raise DataContractError("Ledger record missing local_gate_v1 hitl_status")
        if entry.get("approval_is_not_execution_authorisation") is not True:
            raise DataContractError("Ledger must state approval is not execution authorisation")
        proposal_hash = str(entry.get("proposal_hash", ""))
        if proposal_hash != current_hash:
            raise DataContractError(
                "Stale or mismatched proposal hash in review ledger "
                f"(record {entry.get('decision_id')})"
            )
        if require_simulated_label and not entry.get("simulated_reviewer"):
            raise DataContractError("Release 1 assurance requires simulated_reviewer label")
        key = (
            str(entry.get("proposal_id")),
            proposal_hash,
            str(entry.get("decision")),
        )
        if key in seen:
            raise DataContractError("Duplicate review ledger entry (replay)")
        seen.add(key)
        if str(entry.get("decision")) == "edit" and not entry.get("edited_proposal"):
            raise DataContractError("Edit decision missing edited_proposal payload")
