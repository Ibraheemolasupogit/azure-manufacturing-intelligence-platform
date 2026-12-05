"""CLI for industrial streaming and medallion pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from manufacturing_intelligence.common.exceptions import ManufacturingIntelligenceError
from manufacturing_intelligence.industrial_streaming.config import load_industrial_streaming_config
from manufacturing_intelligence.industrial_streaming.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_streaming.pipeline import run_streaming_pipeline


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run governed local industrial streaming and medallion pipeline (M06)."
    )
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--output-directory", type=Path, default=None)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--validate-config-only", action="store_true")
    parser.add_argument("--validate-existing-run", action="store_true")
    args = parser.parse_args()
    try:
        if args.validate_config_only:
            config = load_industrial_streaming_config(args.config)
            print(
                "Industrial streaming config valid: "
                f"{config.sources.telemetry_jsonl} -> {config.paths.output_directory}"
            )
            return 0
        if args.validate_existing_run:
            validate_existing_run(args.config, args.output_directory)
            print("Existing industrial streaming run is valid.")
            return 0
        result = run_streaming_pipeline(
            args.config,
            output_directory=args.output_directory,
            overwrite=args.overwrite or None,
            resume=args.resume,
        )
    except (ManufacturingIntelligenceError, ValueError) as exc:
        print(str(exc))
        return 1
    status = "interrupted" if result.interrupted else "completed"
    print(
        f"Industrial streaming run {result.run_id} {status}; "
        f"bronze={result.bronze_records_written} silver_accepted={result.silver_accepted}; "
        f"manifest at {result.manifest_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
