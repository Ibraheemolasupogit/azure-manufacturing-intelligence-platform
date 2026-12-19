"""Validate existing vertical slice outputs."""

from __future__ import annotations

import json
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_vertical_slice.config import load_vertical_slice_config
from manufacturing_intelligence.industrial_vertical_slice.definitions import (
    APPEND_ONLY_ARTEFACTS,
    CAPABILITY_STATUS,
    EVIDENCE_CONTRACT_VERSION,
    VERTICAL_SLICE_FRAMEWORK_VERSION,
)


def validate_existing_run(config_path: Path | None, output_directory: Path | None) -> None:
    config = load_vertical_slice_config(config_path)
    out_dir = output_directory or config.output_directory
    manifest_path = out_dir / "industrial_vertical_slice_manifest.json"
    if not manifest_path.is_file():
        raise DataContractError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    analytical = manifest.get("analytical_evidence", {})
    if analytical.get("vertical_slice_framework_version") != VERTICAL_SLICE_FRAMEWORK_VERSION:
        raise DataContractError("Vertical slice framework version mismatch")
    if analytical.get("evidence_contract_version") != EVIDENCE_CONTRACT_VERSION:
        raise DataContractError("Evidence contract version mismatch")
    if analytical.get("capability_status") != CAPABILITY_STATUS:
        raise DataContractError("capability_status must be simulated_grounding_v1")
    if analytical.get("synthetic_data_only") is not True:
        raise DataContractError("Manifest must declare synthetic_data_only=true")
    artefacts = analytical.get("artefacts", {})
    for name, metadata in artefacts.items():
        path = Path(str(metadata["path"]))
        if not path.is_file():
            raise DataContractError(f"Manifest artefact missing for {name}: {path}")
        if name in APPEND_ONLY_ARTEFACTS:
            continue
        if sha256_file(path) != str(metadata["sha256"]):
            raise DataContractError(f"Checksum mismatch for {name}: {path}")

    proposal_path = out_dir / "maintenance_proposal.json"
    proposal = json.loads(proposal_path.read_text(encoding="utf-8"))
    if proposal.get("prohibited_autonomous_execution") is not True:
        raise DataContractError("Maintenance proposal must prohibit autonomous execution")
    if proposal.get("reviewer_required") is not True:
        raise DataContractError("Maintenance proposal must require reviewer")
