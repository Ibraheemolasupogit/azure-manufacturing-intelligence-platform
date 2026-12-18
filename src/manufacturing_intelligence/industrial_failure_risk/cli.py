"""CLI for industrial failure-risk evaluation."""

from __future__ import annotations

import argparse
from pathlib import Path

from manufacturing_intelligence.industrial_failure_risk.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_failure_risk.pipeline import run_failure_risk_evaluation


def main() -> None:
    parser = argparse.ArgumentParser(description="Industrial failure-risk evaluation")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--output-directory", type=Path, default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--validate-existing-run", action="store_true")
    args = parser.parse_args()
    if args.validate_existing_run:
        validate_existing_run(args.config, args.output_directory)
        print("Existing failure-risk run is valid.")
        return
    result = run_failure_risk_evaluation(
        args.config,
        output_directory=args.output_directory,
        overwrite=args.overwrite or None,
    )
    print(
        f"Failure-risk run {result.run_id} labeled {result.rows_labeled} rows "
        f"in {result.output_directory}"
    )


if __name__ == "__main__":
    main()
