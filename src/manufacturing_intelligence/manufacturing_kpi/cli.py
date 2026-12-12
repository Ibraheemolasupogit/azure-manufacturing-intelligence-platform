"""CLI for manufacturing KPI engine."""

from __future__ import annotations

import argparse
from pathlib import Path

from manufacturing_intelligence.common.exceptions import ManufacturingIntelligenceError
from manufacturing_intelligence.manufacturing_kpi.config import load_manufacturing_kpi_config
from manufacturing_intelligence.manufacturing_kpi.existing_run import validate_existing_run
from manufacturing_intelligence.manufacturing_kpi.pipeline import run_manufacturing_kpi


def main() -> int:
    parser = argparse.ArgumentParser(description="Run governed manufacturing KPI and OEE engine.")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--output-directory", type=Path, default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--validate-config-only", action="store_true")
    parser.add_argument("--validate-existing-run", action="store_true")
    args = parser.parse_args()
    try:
        if args.validate_config_only:
            config = load_manufacturing_kpi_config(args.config)
            print(
                "Manufacturing KPI config valid: "
                f"{config.paths.production_events_path} -> {config.paths.output_directory}"
            )
            return 0
        if args.validate_existing_run:
            validate_existing_run(args.config, args.output_directory)
            print("Existing manufacturing KPI run is valid.")
            return 0
        result = run_manufacturing_kpi(
            args.config,
            output_directory=args.output_directory,
            overwrite=args.overwrite or None,
        )
    except ManufacturingIntelligenceError as exc:
        print(str(exc))
        return 1
    print(
        f"Manufacturing KPI run {result.run_id} wrote "
        f"{result.machine_record_count} machine records to {result.output_directory}"
    )
    return 0
