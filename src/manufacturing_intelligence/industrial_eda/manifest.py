"""Manifest writer for industrial EDA runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_eda.config import IndustrialEdaConfig
from manufacturing_intelligence.industrial_eda.definitions import EDA_FRAMEWORK_VERSION


@dataclass(frozen=True)
class EdaRunMetadata:
    run_id: str
    manifest_path: Path


def write_manifest(
    config: IndustrialEdaConfig,
    *,
    run_id: str,
    input_hashes: dict[str, str],
    study_ids: list[str],
    artefact_paths: dict[str, Path],
    output_directory: Path,
    runtime_metadata: dict[str, Any],
) -> EdaRunMetadata:
    manifest_path = output_directory / "industrial_eda_manifest.json"
    analytical_payload = {
        "run_id": run_id,
        "profile_version": config.profile_version,
        "eda_framework_version": EDA_FRAMEWORK_VERSION,
        "random_seed": config.random_seed,
        "confidence_level": config.confidence_level,
        "synthetic_data_only": True,
        "study_ids": study_ids,
        "source_paths": {
            "production_events_path": str(config.paths.production_events_path),
            "quality_checks_path": str(config.paths.quality_checks_path),
            "fault_telemetry_path": (
                str(config.paths.fault_telemetry_path)
                if config.paths.fault_telemetry_path
                else None
            ),
            "fault_labels_path": (
                str(config.paths.fault_labels_path) if config.paths.fault_labels_path else None
            ),
            "output_directory": str(output_directory),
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
    return EdaRunMetadata(run_id=run_id, manifest_path=manifest_path)
