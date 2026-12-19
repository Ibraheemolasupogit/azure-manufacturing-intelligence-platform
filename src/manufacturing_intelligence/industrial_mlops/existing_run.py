"""Validate existing industrial MLOps lifecycle outputs."""

from __future__ import annotations

import json
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_mlops.config import load_industrial_mlops_config
from manufacturing_intelligence.industrial_mlops.definitions import MLOPS_FRAMEWORK_VERSION
from manufacturing_intelligence.industrial_mlops.registry import (
    get_approved_champion,
    validate_version_integrity,
)


def validate_existing_run(config_path: Path | None, output_directory: Path | None) -> None:
    config = load_industrial_mlops_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    manifest_path = out_dir / "industrial_mlops_manifest.json"
    if not manifest_path.is_file():
        raise DataContractError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    analytical = manifest.get("analytical_evidence", manifest)
    if analytical.get("mlops_framework_version") != MLOPS_FRAMEWORK_VERSION:
        raise DataContractError("MLOps framework version mismatch in manifest")
    if analytical.get("synthetic_data_only") is not True:
        raise DataContractError("Manifest must declare synthetic_data_only=true")
    if analytical.get("production_serving_enabled") is not False:
        raise DataContractError("Manifest must declare production_serving_enabled=false")
    if analytical.get("gate_c_prime_complete") is not False:
        raise DataContractError("Gate C' must remain incomplete in UPGRADE-M13 evidence")
    artefacts = analytical.get("artefacts", {})
    for name, metadata in artefacts.items():
        path = Path(str(metadata["path"]))
        if not path.is_file():
            raise DataContractError(f"Manifest artefact missing for {name}: {path}")
        if sha256_file(path) != str(metadata["sha256"]):
            raise DataContractError(f"Checksum mismatch for {name}: {path}")
    champion = get_approved_champion(out_dir)
    if champion is None:
        raise DataContractError("Lifecycle manifest valid but no approved champion registered")
    if not validate_version_integrity(champion):
        raise DataContractError("Approved champion failed integrity validation")
