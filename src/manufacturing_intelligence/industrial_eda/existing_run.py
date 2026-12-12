"""Validate existing industrial EDA outputs."""

from __future__ import annotations

import json
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_eda.config import load_industrial_eda_config
from manufacturing_intelligence.industrial_eda.definitions import EDA_FRAMEWORK_VERSION


def validate_existing_run(config_path: Path | None, output_directory: Path | None) -> None:
    config = load_industrial_eda_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    manifest_path = out_dir / "industrial_eda_manifest.json"
    if not manifest_path.is_file():
        raise DataContractError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    analytical = manifest.get("analytical_evidence", manifest)
    if analytical.get("eda_framework_version") != EDA_FRAMEWORK_VERSION:
        raise DataContractError("EDA framework version mismatch in manifest")
    if analytical.get("synthetic_data_only") is not True:
        raise DataContractError("Manifest must declare synthetic_data_only=true")
    artefacts = analytical.get("artefacts", {})
    for name, metadata in artefacts.items():
        path = Path(str(metadata["path"]))
        if not path.is_file():
            raise DataContractError(f"Manifest artefact missing for {name}: {path}")
        if sha256_file(path) != str(metadata["sha256"]):
            raise DataContractError(f"Checksum mismatch for {name}: {path}")
    _validate_study_payload(out_dir / "studies" / "industrial_eda_studies.json")


def _validate_study_payload(studies_path: Path) -> None:
    if not studies_path.is_file():
        raise DataContractError(f"Missing studies payload: {studies_path}")
    payload = json.loads(studies_path.read_text(encoding="utf-8"))
    if not isinstance(payload, list) or not payload:
        raise DataContractError("Studies payload must be a non-empty list")
    expected = {
        "study_a_production_performance",
        "study_b_manufacturing_quality",
        "study_c_equipment_telemetry",
        "study_d_cross_domain",
    }
    found = {str(item.get("study_id")) for item in payload if isinstance(item, dict)}
    if not expected.issubset(found):
        missing = sorted(expected - found)
        raise DataContractError(f"Missing expected studies: {missing}")
