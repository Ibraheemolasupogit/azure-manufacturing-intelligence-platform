"""Validate existing M06 streaming runs."""

from __future__ import annotations

import json
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_streaming.checkpoint import (
    load_checkpoint,
    validate_checkpoint_integrity,
)
from manufacturing_intelligence.industrial_streaming.config import load_industrial_streaming_config


def validate_existing_run(config_path: Path | None, output_directory: Path | None) -> None:
    config = load_industrial_streaming_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    manifest_path = out_dir / "streaming_medallion_manifest.json"
    if not manifest_path.is_file():
        raise DataContractError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("synthetic_data_only") is not True:
        raise DataContractError("Manifest must declare synthetic_data_only=true")
    observability = manifest.get("observability", {})
    obs_path = Path(str(observability.get("path", "")))
    if not obs_path.is_file():
        raise DataContractError(f"Missing observability report: {obs_path}")
    if sha256_file(obs_path) != str(observability.get("sha256")):
        raise DataContractError("Observability checksum mismatch")
    obs_payload = json.loads(obs_path.read_text(encoding="utf-8"))
    replay_outcome = str(obs_payload.get("replay_outcome", ""))
    if replay_outcome != "completed":
        raise DataContractError(
            f"Run is not completed (replay_outcome={replay_outcome!r}); "
            "interrupted or partial publication cannot pass validate-existing-run"
        )
    checkpoint = load_checkpoint(out_dir)
    if checkpoint is not None and checkpoint.interrupted:
        raise DataContractError(
            "Checkpoint still marked interrupted=true; finish resume before validation"
        )
    bronze_path = out_dir / "bronze" / "raw_deliveries.jsonl"
    issues = validate_checkpoint_integrity(out_dir, bronze_path)
    if issues:
        raise DataContractError("; ".join(issues))
    for zone in ("bronze", "silver", "gold"):
        zone_payload = manifest.get("zones", {}).get(zone, {})
        artefacts = zone_payload.get("artefacts", {})
        for name, metadata in artefacts.items():
            path = Path(str(metadata["path"]))
            if not path.is_file():
                raise DataContractError(f"Missing {zone} artefact {name}: {path}")
            if sha256_file(path) != str(metadata["sha256"]):
                raise DataContractError(f"Checksum mismatch for {zone}/{name}")
