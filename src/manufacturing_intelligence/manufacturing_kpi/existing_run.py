"""Validate existing manufacturing KPI outputs."""

from __future__ import annotations

import json
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.manufacturing_kpi.config import load_manufacturing_kpi_config
from manufacturing_intelligence.manufacturing_kpi.definitions import KPI_DEFINITION_VERSION


def validate_existing_run(config_path: Path | None, output_directory: Path | None) -> None:
    config = load_manufacturing_kpi_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    manifest_path = out_dir / "manufacturing_kpi_manifest.json"
    if not manifest_path.is_file():
        raise DataContractError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("kpi_definition_version") != KPI_DEFINITION_VERSION:
        raise DataContractError("KPI definition version mismatch in manifest")
    if manifest.get("synthetic_data_only") is not True:
        raise DataContractError("Manifest must declare synthetic_data_only=true")
    artefacts = manifest.get("artefacts", {})
    for name, metadata in artefacts.items():
        path = Path(str(metadata["path"]))
        if not path.is_file():
            raise DataContractError(f"Manifest artefact missing for {name}: {path}")
        if sha256_file(path) != str(metadata["sha256"]):
            raise DataContractError(f"Checksum mismatch for {name}: {path}")
    _recompute_sample_machine_record(out_dir / "machine_kpi_records.jsonl")


def _recompute_sample_machine_record(machine_path: Path) -> None:
    if not machine_path.is_file():
        raise DataContractError(f"Missing machine KPI records: {machine_path}")
    first_line = next(
        (line for line in machine_path.read_text(encoding="utf-8").splitlines() if line.strip()),
        None,
    )
    if first_line is None:
        return
    record = json.loads(first_line)
    availability = record.get("availability", {})
    performance = record.get("performance", {})
    quality = record.get("quality", {})
    if record.get("oee_status") != "measured":
        return
    a_val = availability.get("value")
    p_val = performance.get("value")
    q_val = quality.get("value")
    stored_oee = record.get("oee")
    if None in (a_val, p_val, q_val, stored_oee):
        raise DataContractError("Measured OEE record missing component values")
    recomputed = float(a_val) * float(p_val) * float(q_val)
    if abs(float(stored_oee) - recomputed) > 1e-9:
        raise DataContractError("Stored OEE does not match availability*performance*quality")
