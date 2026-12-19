"""Validate existing industrial experimentation outputs."""

from __future__ import annotations

import json
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_experimentation.config import (
    load_industrial_experimentation_config,
)
from manufacturing_intelligence.industrial_experimentation.definitions import (
    EXPERIMENTATION_FRAMEWORK_VERSION,
)


def validate_existing_run(config_path: Path | None, output_directory: Path | None) -> None:
    config = load_industrial_experimentation_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    manifest_path = out_dir / "industrial_experimentation_manifest.json"
    if not manifest_path.is_file():
        raise DataContractError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    analytical = manifest.get("analytical_evidence", manifest)
    if analytical.get("experimentation_framework_version") != EXPERIMENTATION_FRAMEWORK_VERSION:
        raise DataContractError("Experimentation framework version mismatch in manifest")
    if analytical.get("synthetic_data_only") is not True:
        raise DataContractError("Manifest must declare synthetic_data_only=true")
    if analytical.get("production_causal_claim") is not False:
        raise DataContractError("Manifest must declare production_causal_claim=false")
    artefacts = analytical.get("artefacts", {})
    for name, metadata in artefacts.items():
        path = Path(str(metadata["path"]))
        if not path.is_file():
            raise DataContractError(f"Manifest artefact missing for {name}: {path}")
        if sha256_file(path) != str(metadata["sha256"]):
            raise DataContractError(f"Checksum mismatch for {name}: {path}")
    assignment_path = out_dir / "experiment" / "assignment_manifest.json"
    if not assignment_path.is_file():
        raise DataContractError(f"Missing assignment manifest: {assignment_path}")
    rct_path = out_dir / "summaries" / "rct_analysis.json"
    if not rct_path.is_file():
        raise DataContractError(f"Missing RCT summary: {rct_path}")
    rct = json.loads(rct_path.read_text(encoding="utf-8"))
    primary = rct.get("primary_outcome", {})
    if primary.get("status") == "available":
        _validate_sign_convention(primary)
    limitation_path = out_dir / "reports" / "assumption_limitation_register.json"
    if not limitation_path.is_file():
        raise DataContractError(f"Missing limitation register: {limitation_path}")


def _validate_sign_convention(primary: dict[str, object]) -> None:
    if primary.get("sign_convention") != "positive_difference_increases_outcome_vs_control":
        raise DataContractError("Unexpected outcome sign convention in RCT primary outcome")
