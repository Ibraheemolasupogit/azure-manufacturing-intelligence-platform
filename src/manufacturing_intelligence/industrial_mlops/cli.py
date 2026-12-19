"""CLI for industrial MLOps lifecycle."""

from __future__ import annotations

import argparse
from pathlib import Path

from manufacturing_intelligence.industrial_mlops.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_mlops.pipeline import run_industrial_mlops_lifecycle


def main() -> None:
    parser = argparse.ArgumentParser(description="Industrial MLOps lifecycle (UPGRADE-M13)")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--output-directory", type=Path, default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--validate-existing-run", action="store_true")
    args = parser.parse_args()
    if args.validate_existing_run:
        validate_existing_run(args.config, args.output_directory)
        print("Existing MLOps lifecycle run is valid.")
        return
    result = run_industrial_mlops_lifecycle(
        args.config,
        output_directory=args.output_directory,
        overwrite=args.overwrite or None,
    )
    print(
        f"MLOps lifecycle {result.run_id} complete in {result.output_directory} "
        f"(m10_promotion_approved={result.m10_promotion_approved})"
    )


if __name__ == "__main__":
    main()
