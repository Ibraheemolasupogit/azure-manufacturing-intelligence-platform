"""Manifest writer for industrial experimentation runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_experimentation.config import (
    IndustrialExperimentationConfig,
)
from manufacturing_intelligence.industrial_experimentation.definitions import (
    DISCLAIMER_M04_OBSERVATIONAL,
    DISCLAIMER_NO_PRODUCTION_CAUSAL,
    DISCLAIMER_SYNTHETIC_SIMULATOR,
    EXPERIMENTATION_FRAMEWORK_VERSION,
)


@dataclass(frozen=True)
class ExperimentationRunMetadata:
    run_id: str
    manifest_path: Path


def write_manifest(
    config: IndustrialExperimentationConfig,
    *,
    run_id: str,
    input_hashes: dict[str, str],
    artefact_paths: dict[str, Path],
    output_directory: Path,
    runtime_metadata: dict[str, Any],
    experiment_summary: dict[str, Any],
) -> ExperimentationRunMetadata:
    manifest_path = output_directory / "industrial_experimentation_manifest.json"
    analytical_payload = {
        "run_id": run_id,
        "profile_version": config.profile_version,
        "experimentation_framework_version": EXPERIMENTATION_FRAMEWORK_VERSION,
        "synthetic_data_only": True,
        "production_causal_claim": False,
        "disclaimers": [
            DISCLAIMER_SYNTHETIC_SIMULATOR,
            DISCLAIMER_M04_OBSERVATIONAL,
            DISCLAIMER_NO_PRODUCTION_CAUSAL,
        ],
        "experiment_summary": experiment_summary,
        "source_paths": {
            "output_directory": str(output_directory),
            "m04_reliability_observations_path": (
                str(config.paths.m04_reliability_observations_path)
                if config.paths.m04_reliability_observations_path
                else None
            ),
        },
        "input_hashes": input_hashes,
        "artefacts": {
            name: {
                "path": str(path),
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
            for name, path in artefact_paths.items()
            if path.is_file()
        },
    }
    payload = {
        "analytical_evidence": analytical_payload,
        "runtime_metadata": runtime_metadata,
    }
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return ExperimentationRunMetadata(run_id=run_id, manifest_path=manifest_path)
