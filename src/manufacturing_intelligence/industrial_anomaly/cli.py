"""CLI for industrial anomaly evaluation."""

from __future__ import annotations

import argparse
from pathlib import Path

from manufacturing_intelligence.common.exceptions import ManufacturingIntelligenceError
from manufacturing_intelligence.industrial_anomaly.config import load_anomaly_evaluation_config
from manufacturing_intelligence.industrial_anomaly.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_anomaly.pipeline import run_anomaly_evaluation


def main() -> int:
    parser = argparse.ArgumentParser(description="Run leakage-safe industrial anomaly evaluation.")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--output-directory", type=Path, default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--validate-config-only", action="store_true")
    parser.add_argument("--validate-existing-run", action="store_true")
    args = parser.parse_args()
    try:
        if args.validate_config_only:
            config = load_anomaly_evaluation_config(args.config)
            print(
                "Anomaly evaluation config valid: "
                f"{config.paths.telemetry_path} -> {config.paths.output_directory}"
            )
            return 0
        if args.validate_existing_run:
            validate_existing_run(args.config, args.output_directory)
            print("Existing anomaly evaluation run is valid.")
            return 0
        result = run_anomaly_evaluation(
            args.config,
            output_directory=args.output_directory,
            overwrite=args.overwrite or None,
        )
    except ManufacturingIntelligenceError as exc:
        print(str(exc))
        return 1
    print(
        f"Anomaly evaluation {result.run_id} scored {result.rows_scored} rows; "
        f"report at {result.report_path}"
    )
    return 0
