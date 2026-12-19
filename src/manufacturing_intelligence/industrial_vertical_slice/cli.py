"""CLI for industrial vertical slice integration."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from manufacturing_intelligence.industrial_vertical_slice.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_vertical_slice.human_review import (
    append_review_decision,
    validate_review_ledger,
)
from manufacturing_intelligence.industrial_vertical_slice.pipeline import run_vertical_slice
from manufacturing_intelligence.industrial_vertical_slice.proposal import MaintenanceProposal
from manufacturing_intelligence.industrial_vertical_slice.release1_assurance import (
    run_release1_assurance,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Industrial intelligence vertical slice (M11)")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--output-directory", type=Path, default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--validate-existing-run", action="store_true")
    parser.add_argument("--validate-review-ledger", action="store_true")
    parser.add_argument("--run-release1-assurance", action="store_true")
    parser.add_argument("--record-review", action="store_true")
    parser.add_argument("--proposal-path", type=Path, default=None)
    parser.add_argument("--ledger-path", type=Path, default=None)
    parser.add_argument("--reviewer-id", type=str, default=None)
    parser.add_argument("--decision", type=str, default=None, choices=["approve", "deny", "edit"])
    parser.add_argument("--reason", type=str, default=None)
    parser.add_argument("--edited-proposal-json", type=Path, default=None)
    args = parser.parse_args()

    if args.validate_existing_run:
        validate_existing_run(args.config, args.output_directory)
        print("Existing vertical slice run is valid.")
        return

    if args.validate_review_ledger:
        out_dir = args.output_directory
        if not out_dir or not args.proposal_path:
            raise SystemExit("--output-directory and --proposal-path required")
        validate_review_ledger(
            out_dir / "human_review_ledger.jsonl",
            proposal_path=args.proposal_path,
        )
        print("Review ledger is valid against the maintenance proposal.")
        return

    if args.run_release1_assurance:
        assurance = run_release1_assurance(
            args.config or Path("configs/industrial_vertical_slice_release1_local.yaml"),
            overwrite=True,
        )
        print(
            f"Release 1 assurance run {assurance.run_id} complete; "
            f"simulated review {assurance.review_decision_id}"
        )
        return

    if args.record_review:
        if not args.proposal_path or not args.ledger_path:
            raise SystemExit("--proposal-path and --ledger-path required for --record-review")
        if not args.reviewer_id or not args.decision or not args.reason:
            raise SystemExit("--reviewer-id, --decision, and --reason required for --record-review")
        proposal_payload = json.loads(args.proposal_path.read_text(encoding="utf-8"))
        proposal_hash = str(proposal_payload.get("proposal_integrity_hash", ""))
        proposal = MaintenanceProposal(
            proposal_id=str(proposal_payload["proposal_id"]),
            proposal_hash=proposal_hash,
            payload=proposal_payload,
        )
        edited = None
        if args.edited_proposal_json and args.edited_proposal_json.is_file():
            edited = json.loads(args.edited_proposal_json.read_text(encoding="utf-8"))
        record = append_review_decision(
            args.ledger_path,
            proposal=proposal,
            reviewer_id=args.reviewer_id,
            decision=args.decision,
            reason=args.reason,
            edited_proposal_content=edited,
            simulated=False,
        )
        print(f"Recorded review decision {record.decision_id}")
        return

    result = run_vertical_slice(
        args.config,
        output_directory=args.output_directory,
        overwrite=args.overwrite or None,
    )
    print(f"Vertical slice run {result.run_id} written to {result.output_directory}")


if __name__ == "__main__":
    main()
