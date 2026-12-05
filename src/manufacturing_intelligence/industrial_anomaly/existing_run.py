"""Validate existing anomaly evaluation outputs."""

from __future__ import annotations

import json
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_anomaly.config import load_anomaly_evaluation_config


def validate_existing_run(config_path: Path | None, output_directory: Path | None) -> None:
    config = load_anomaly_evaluation_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    manifest_path = out_dir / "anomaly_evaluation_manifest.json"
    report_path = out_dir / config.paths.report_path.name
    if not manifest_path.is_file():
        raise DataContractError(f"Missing manifest: {manifest_path}")
    if not report_path.is_file():
        raise DataContractError(f"Missing evaluation report: {report_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    artefacts = manifest.get("artefacts", {})
    for name, metadata in artefacts.items():
        path = Path(str(metadata["path"]))
        if not path.is_file():
            raise DataContractError(f"Manifest artefact missing for {name}: {path}")
        if sha256_file(path) != str(metadata["sha256"]):
            raise DataContractError(f"Checksum mismatch for {name}: {path}")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if "models" not in report:
        raise DataContractError("Evaluation report missing models section")
    if manifest.get("synthetic_data_only") is not True:
        raise DataContractError("Manifest must declare synthetic_data_only=true")
