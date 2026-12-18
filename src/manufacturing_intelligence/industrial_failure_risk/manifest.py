"""Manifest writer for failure-risk runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_failure_risk.config import FailureRiskConfig
from manufacturing_intelligence.industrial_failure_risk.definitions import (
    FAILURE_RISK_FRAMEWORK_VERSION,
)


@dataclass(frozen=True)
class FailureRiskRunMetadata:
    run_id: str
    manifest_path: Path


def write_manifest(
    config: FailureRiskConfig,
    *,
    run_id: str,
    input_hashes: dict[str, str],
    partition: dict[str, Any],
    asset_partition: dict[str, Any],
    label_policy: dict[str, Any],
    evaluation_summary: dict[str, Any],
    artefact_paths: dict[str, Path],
    output_directory: Path,
    runtime_metadata: dict[str, Any],
) -> FailureRiskRunMetadata:
    manifest_path = output_directory / "failure_risk_manifest.json"
    analytical = {
        "run_id": run_id,
        "profile_version": config.profile_version,
        "failure_risk_framework_version": FAILURE_RISK_FRAMEWORK_VERSION,
        "synthetic_data_only": True,
        "oracle_label_policy": "horizon_labels_only_for_evaluation_not_features",
        "prediction_horizon_hours": config.evaluation.prediction_horizon_hours,
        "input_hashes": input_hashes,
        "chronological_partition": partition,
        "asset_partition": asset_partition,
        "label_policy": label_policy,
        "evaluation_summary": evaluation_summary,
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
        "analytical_evidence": analytical,
        "runtime_metadata": runtime_metadata,
    }
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return FailureRiskRunMetadata(run_id=run_id, manifest_path=manifest_path)
