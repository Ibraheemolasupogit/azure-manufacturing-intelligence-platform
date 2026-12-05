"""Manifest writer for anomaly evaluation runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_anomaly.config import AnomalyEvaluationConfig


@dataclass(frozen=True)
class AnomalyRunMetadata:
    run_id: str
    manifest_path: Path


def write_manifest(
    config: AnomalyEvaluationConfig,
    *,
    run_id: str,
    partition: dict[str, Any],
    asset_partition: dict[str, Any],
    model_metadata: dict[str, Any],
    evaluation_summary: dict[str, Any],
    artefact_paths: dict[str, Path],
    output_directory: Path | None = None,
) -> AnomalyRunMetadata:
    out_dir = output_directory or config.paths.output_directory
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "anomaly_evaluation_manifest.json"
    payload: dict[str, Any] = {
        "run_id": run_id,
        "profile_version": config.profile_version,
        "scoring_regimes": ["operational", "batch_diagnostic"],
        "synthetic_data_only": True,
        "paths": {
            "telemetry_path": str(config.paths.telemetry_path),
            "labels_path": str(config.paths.labels_path),
            "output_directory": str(out_dir),
        },
        "chronological_partition": partition,
        "asset_partition": asset_partition,
        "model_metadata": model_metadata,
        "evaluation_summary": {
            "rows_evaluated": evaluation_summary.get("rows_evaluated"),
            "models": list(evaluation_summary.get("models", {}).keys()),
        },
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
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return AnomalyRunMetadata(run_id=run_id, manifest_path=manifest_path)
