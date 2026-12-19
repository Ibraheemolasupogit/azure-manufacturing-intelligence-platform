"""CLI for industrial experimentation framework."""

from __future__ import annotations

import argparse
from pathlib import Path

from manufacturing_intelligence.common.exceptions import ManufacturingIntelligenceError
from manufacturing_intelligence.industrial_experimentation.config import (
    load_industrial_experimentation_config,
)
from manufacturing_intelligence.industrial_experimentation.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_experimentation.pipeline import (
    run_industrial_experimentation,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run governed industrial experimentation and causal case studies."
    )
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--output-directory", type=Path, default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--validate-config-only", action="store_true")
    parser.add_argument("--validate-existing-run", action="store_true")
    args = parser.parse_args()
    try:
        if args.validate_config_only:
            config = load_industrial_experimentation_config(args.config)
            print(
                "Industrial experimentation config valid: "
                f"{config.machine_count} machines -> {config.paths.output_directory}"
            )
            return 0
        if args.validate_existing_run:
            validate_existing_run(args.config, args.output_directory)
            print("Existing industrial experimentation run is valid.")
            return 0
        result = run_industrial_experimentation(
            args.config,
            output_directory=args.output_directory,
            overwrite=args.overwrite or None,
        )
    except ManufacturingIntelligenceError as exc:
        print(str(exc))
        return 1
    print(
        f"Industrial experimentation run {result.run_id} wrote "
        f"{result.machine_count} machine outcomes to {result.output_directory}"
    )
    return 0
