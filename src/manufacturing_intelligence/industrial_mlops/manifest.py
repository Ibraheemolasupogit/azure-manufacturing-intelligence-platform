"""Manifest writer for industrial MLOps lifecycle runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_mlops.config import MlopsConfig
from manufacturing_intelligence.industrial_mlops.definitions import MLOPS_FRAMEWORK_VERSION


@dataclass(frozen=True)
class MlopsRunMetadata:
    run_id: str
    manifest_path: Path


def write_manifest(
    config: MlopsConfig,
    *,
    run_id: str,
    input_hashes: dict[str, str],
    lifecycle_summary: dict[str, Any],
    artefact_paths: dict[str, Path],
    output_directory: Path,
    runtime_metadata: dict[str, Any],
) -> MlopsRunMetadata:
    manifest_path = output_directory / "industrial_mlops_manifest.json"
    analytical = {
        "run_id": run_id,
        "profile_version": config.profile_version,
        "mlops_framework_version": MLOPS_FRAMEWORK_VERSION,
        "synthetic_data_only": True,
        "production_serving_enabled": False,
        "gate_c_prime_complete": False,
        "promotion_policy_version": config.promotion.policy_version,
        "input_hashes": input_hashes,
        "lifecycle_summary": lifecycle_summary,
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
    payload = {"analytical_evidence": analytical, "runtime_metadata": runtime_metadata}
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return MlopsRunMetadata(run_id=run_id, manifest_path=manifest_path)
