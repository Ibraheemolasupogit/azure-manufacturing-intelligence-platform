"""Manifest writer for industrial reliability runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_reliability.config import IndustrialReliabilityConfig
from manufacturing_intelligence.industrial_reliability.definitions import (
    RELIABILITY_FRAMEWORK_VERSION,
)


@dataclass(frozen=True)
class ReliabilityRunMetadata:
    run_id: str
    manifest_path: Path


def write_manifest(
    config: IndustrialReliabilityConfig,
    *,
    run_id: str,
    input_hashes: dict[str, str],
    artefact_paths: dict[str, Path],
    output_directory: Path,
    runtime_metadata: dict[str, Any],
    cohort_summary: dict[str, Any],
) -> ReliabilityRunMetadata:
    manifest_path = output_directory / "industrial_reliability_manifest.json"
    analytical_payload = {
        "run_id": run_id,
        "profile_version": config.profile_version,
        "reliability_framework_version": RELIABILITY_FRAMEWORK_VERSION,
        "confidence_level": config.confidence_level,
        "synthetic_data_only": True,
        "oracle_label_policy": "ground_truth_labels_checksum_only_not_used_for_inference",
        "cohort_summary": cohort_summary,
        "source_paths": {
            "reliability_observations_path": str(config.paths.reliability_observations_path),
            "failure_events_path": str(config.paths.failure_events_path),
            "maintenance_events_path": str(config.paths.maintenance_events_path),
            "fault_manifest_path": (
                str(config.paths.fault_manifest_path) if config.paths.fault_manifest_path else None
            ),
            "ground_truth_labels_path": (
                str(config.paths.ground_truth_labels_path)
                if config.paths.ground_truth_labels_path
                else None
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
    return ReliabilityRunMetadata(run_id=run_id, manifest_path=manifest_path)
