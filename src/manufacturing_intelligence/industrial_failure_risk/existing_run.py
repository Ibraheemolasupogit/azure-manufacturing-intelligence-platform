"""Validate existing failure-risk runs."""

from __future__ import annotations

import json
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_failure_risk.config import load_failure_risk_config
from manufacturing_intelligence.industrial_failure_risk.definitions import (
    FAILURE_RISK_FRAMEWORK_VERSION,
)


def validate_existing_run(config_path: Path | None, output_directory: Path | None) -> None:
    config = load_failure_risk_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    manifest_path = out_dir / "failure_risk_manifest.json"
    if not manifest_path.is_file():
        raise DataContractError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    analytical = manifest.get("analytical_evidence", manifest)
    if analytical.get("failure_risk_framework_version") != FAILURE_RISK_FRAMEWORK_VERSION:
        raise DataContractError("Failure-risk framework version mismatch")
    if analytical.get("synthetic_data_only") is not True:
        raise DataContractError("Manifest must declare synthetic_data_only=true")
    artefacts = analytical.get("artefacts", {})
    for name, metadata in artefacts.items():
        path = Path(str(metadata["path"]))
        if not path.is_file():
            raise DataContractError(f"Missing artefact {name}: {path}")
        if sha256_file(path) != str(metadata["sha256"]):
            raise DataContractError(f"Checksum mismatch for {name}: {path}")
