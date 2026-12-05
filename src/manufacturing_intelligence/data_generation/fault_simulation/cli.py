"""CLI for fault scenario generation (UPGRADE-M04)."""

from __future__ import annotations

import argparse
from pathlib import Path

from manufacturing_intelligence.data_generation.fault_simulation.config import (
    default_output_dir,
    load_fault_config,
)
from manufacturing_intelligence.data_generation.fault_simulation.engine import (
    generate_fault_scenarios,
    validate_fault_generation_run,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate deterministic industrial fault and failure scenarios."
    )
    parser.add_argument("--config", type=Path, default=None, help="Fault simulation YAML config.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory (must be under .generated/).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace existing fault generation artefacts.",
    )
    parser.add_argument(
        "--validate-existing",
        action="store_true",
        help="Validate an existing fault generation run.",
    )
    parser.add_argument(
        "--validate-config-only",
        action="store_true",
        help="Load configuration without writing files.",
    )
    args = parser.parse_args()

    if args.validate_config_only:
        config = load_fault_config(args.config)
        print(
            "Fault simulation config valid: "
            f"{config.profile_version}, {config.generation_mode}, seed {config.random_seed}"
        )
        return 0

    output_dir = args.output_dir or default_output_dir()

    if args.validate_existing:
        validate_fault_generation_run(output_dir)
        print(f"Fault generation run is valid in {output_dir}")
        return 0

    result = generate_fault_scenarios(
        config_path=args.config,
        output_dir=output_dir,
        overwrite=args.overwrite,
    )
    print(f"Generated fault scenario run {result.run_id} in {result.output_dir}")
    for dataset in result.datasets:
        print(f"- {dataset.dataset_name}: {dataset.row_count} rows -> {dataset.path.name}")
    stats = result.statistics
    print(
        f"Assets={stats['asset_count']} failures={stats['failure_count']} "
        f"censored={stats['right_censored_observation_count']}"
    )
    return 0
