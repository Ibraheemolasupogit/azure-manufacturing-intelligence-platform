"""UPGRADE-M11A Release 1 local demonstration assurance."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from manufacturing_intelligence.common.exceptions import ConfigurationError
from manufacturing_intelligence.industrial_vertical_slice.config import load_vertical_slice_config
from manufacturing_intelligence.industrial_vertical_slice.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_vertical_slice.human_review import (
    append_review_decision,
    ledger_has_review_decisions,
    validate_review_ledger,
)
from manufacturing_intelligence.industrial_vertical_slice.pipeline import run_vertical_slice
from manufacturing_intelligence.industrial_vertical_slice.proposal import MaintenanceProposal


@dataclass(frozen=True)
class Release1AssuranceResult:
    run_id: str
    output_directory: Path
    review_decision_id: str


def resolve_release1_output_directory(config_path: Path, *, overwrite: bool) -> Path:
    """Pick an output directory that will not destroy an existing reviewed ledger."""
    config = load_vertical_slice_config(config_path)
    primary = config.output_directory
    ledger = primary / "human_review_ledger.jsonl"
    if not overwrite or not ledger_has_review_decisions(ledger):
        return primary
    alternate = primary.parent / f"{primary.name}_acceptance_rerun"
    if ledger_has_review_decisions(alternate / "human_review_ledger.jsonl"):
        raise ConfigurationError(
            f"Reviewed ledgers already exist under {primary} and {alternate}. "
            "Archive those directories before another Release 1 assurance demonstration."
        )
    return alternate


def run_release1_assurance(
    config_path: Path,
    *,
    overwrite: bool = True,
    record_simulated_approval: bool = True,
) -> Release1AssuranceResult:
    output_directory = resolve_release1_output_directory(config_path, overwrite=overwrite)
    result = run_vertical_slice(
        config_path,
        output_directory=output_directory,
        overwrite=overwrite,
    )
    out_dir = result.output_directory
    proposal_path = out_dir / "maintenance_proposal.json"
    ledger_path = out_dir / "human_review_ledger.jsonl"

    decision_id = ""
    if record_simulated_approval:
        proposal_payload = json.loads(proposal_path.read_text(encoding="utf-8"))
        proposal = MaintenanceProposal(
            proposal_id=str(proposal_payload["proposal_id"]),
            proposal_hash=str(proposal_payload["proposal_integrity_hash"]),
            payload=proposal_payload,
        )
        record = append_review_decision(
            ledger_path,
            proposal=proposal,
            reviewer_id="release1-local-assurance",
            decision="approve",
            reason="M11A simulated reviewer — not operational human approval",
            simulated=True,
        )
        decision_id = record.decision_id

    validate_existing_run(config_path, out_dir)
    validate_review_ledger(
        ledger_path,
        proposal_path=proposal_path,
        require_simulated_label=record_simulated_approval,
    )
    return Release1AssuranceResult(
        run_id=result.run_id,
        output_directory=out_dir,
        review_decision_id=decision_id,
    )
