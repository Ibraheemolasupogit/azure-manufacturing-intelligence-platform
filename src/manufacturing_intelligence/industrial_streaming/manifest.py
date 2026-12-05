"""Manifest and lineage artefacts for M06 medallion outputs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.domain.conventions import INDUSTRIAL_DOMAIN_CONTRACT_VERSION
from manufacturing_intelligence.industrial_streaming.config import IndustrialStreamingConfig
from manufacturing_intelligence.industrial_streaming.contract import (
    STREAMING_EVENT_CONTRACT_VERSION,
)


@dataclass(frozen=True)
class StreamingRunMetadata:
    run_id: str
    manifest_path: Path


def write_manifests(
    config: IndustrialStreamingConfig,
    *,
    run_id: str,
    artefact_paths: dict[str, Path],
    observability_path: Path,
    lineage_records: list[dict[str, Any]],
) -> StreamingRunMetadata:
    output_directory = config.paths.output_directory
    output_directory.mkdir(parents=True, exist_ok=True)
    bronze_manifest = _zone_manifest(
        zone="bronze",
        run_id=run_id,
        profile_version=config.profile_version,
        artefact_paths={
            key: path for key, path in artefact_paths.items() if key.startswith("bronze")
        },
    )
    silver_manifest = _zone_manifest(
        zone="silver",
        run_id=run_id,
        profile_version=config.profile_version,
        artefact_paths={
            key: path for key, path in artefact_paths.items() if key.startswith("silver")
        },
    )
    gold_manifest = _zone_manifest(
        zone="gold",
        run_id=run_id,
        profile_version=config.profile_version,
        artefact_paths={
            key: path for key, path in artefact_paths.items() if key.startswith("gold")
        },
    )
    root_manifest_path = output_directory / "streaming_medallion_manifest.json"
    root_payload: dict[str, Any] = {
        "run_id": run_id,
        "profile_version": config.profile_version,
        "synthetic_data_only": True,
        "streaming_event_contract_version": STREAMING_EVENT_CONTRACT_VERSION,
        "industrial_domain_contract_version": INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
        "delivery_guarantee": (
            "At-least-once simulated delivery into bronze; "
            "silver idempotent deduplication; no distributed exactly-once claim."
        ),
        "zones": {
            "bronze": bronze_manifest,
            "silver": silver_manifest,
            "gold": gold_manifest,
        },
        "observability": {
            "path": str(observability_path),
            "sha256": sha256_file(observability_path),
        },
        "artefacts": _artefact_index(artefact_paths),
        "replay_metadata": {
            "random_seed": config.random_seed,
            "simulator_replay_seed": config.simulator.replay_seed,
        },
    }
    root_manifest_path.write_text(
        json.dumps(root_payload, indent=2, sort_keys=True), encoding="utf-8"
    )
    lineage_path = output_directory / "lineage-records.json"
    lineage_path.write_text(json.dumps(lineage_records, indent=2, sort_keys=True), encoding="utf-8")
    contract_pointer = output_directory / "event_contract_reference.json"
    contract_pointer.write_text(
        json.dumps(
            {
                "contract_file": "data/contracts/industrial_streaming_event_contract.v1.json",
                "contract_version": STREAMING_EVENT_CONTRACT_VERSION,
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return StreamingRunMetadata(run_id=run_id, manifest_path=root_manifest_path)


def _zone_manifest(
    *,
    zone: str,
    run_id: str,
    profile_version: str,
    artefact_paths: dict[str, Path],
) -> dict[str, Any]:
    return {
        "zone": zone,
        "run_id": run_id,
        "profile_version": profile_version,
        "artefacts": _artefact_index(artefact_paths),
    }


def _artefact_index(paths: dict[str, Path]) -> dict[str, Any]:
    index: dict[str, Any] = {}
    for name, path in sorted(paths.items()):
        if not path.is_file():
            continue
        index[name] = {
            "path": str(path),
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
        }
    return index
