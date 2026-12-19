"""Manifest writer for vertical slice runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_vertical_slice.config import VerticalSliceConfig
from manufacturing_intelligence.industrial_vertical_slice.definitions import (
    CAPABILITY_STATUS,
    EVIDENCE_CONTRACT_VERSION,
    HITL_STATUS,
    VERTICAL_SLICE_FRAMEWORK_VERSION,
)


@dataclass(frozen=True)
class VerticalSliceRunMetadata:
    run_id: str
    manifest_path: Path


def write_manifest(
    config: VerticalSliceConfig,
    *,
    run_id: str,
    upstream_fingerprints: dict[str, str],
    lineage: dict[str, Any],
    artefact_paths: dict[str, Path],
    output_directory: Path,
    runtime_metadata: dict[str, Any],
) -> VerticalSliceRunMetadata:
    manifest_path = output_directory / "industrial_vertical_slice_manifest.json"
    analytical = {
        "run_id": run_id,
        "profile_version": config.profile_version,
        "vertical_slice_framework_version": VERTICAL_SLICE_FRAMEWORK_VERSION,
        "evidence_contract_version": EVIDENCE_CONTRACT_VERSION,
        "capability_status": CAPABILITY_STATUS,
        "hitl_status": HITL_STATUS,
        "synthetic_data_only": True,
        "upstream_fingerprints": upstream_fingerprints,
        "lineage": lineage,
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
    payload = {"analytical_evidence": analytical, "runtime_metadata": runtime_metadata}
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return VerticalSliceRunMetadata(run_id=run_id, manifest_path=manifest_path)
