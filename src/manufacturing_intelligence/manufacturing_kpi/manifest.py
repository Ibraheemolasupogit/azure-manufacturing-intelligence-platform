"""Manifest writer for manufacturing KPI runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.manufacturing_kpi.config import ManufacturingKpiConfig
from manufacturing_intelligence.manufacturing_kpi.definitions import KPI_DEFINITION_VERSION


@dataclass(frozen=True)
class KpiRunMetadata:
    run_id: str
    manifest_path: Path


def write_manifest(
    config: ManufacturingKpiConfig,
    *,
    run_id: str,
    input_hashes: dict[str, str],
    machine_count: int,
    artefact_paths: dict[str, Path],
    output_directory: Path,
) -> KpiRunMetadata:
    manifest_path = output_directory / "manufacturing_kpi_manifest.json"
    payload: dict[str, Any] = {
        "run_id": run_id,
        "profile_version": config.profile_version,
        "kpi_definition_version": KPI_DEFINITION_VERSION,
        "synthetic_data_only": True,
        "generate_synthetic_time_evidence": config.generate_synthetic_time_evidence,
        "source_paths": {
            "production_events_path": str(config.paths.production_events_path),
            "time_evidence_path": (
                str(config.paths.time_evidence_path) if config.paths.time_evidence_path else None
            ),
            "output_directory": str(output_directory),
        },
        "input_hashes": input_hashes,
        "summary": {"machine_kpi_records": machine_count},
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
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return KpiRunMetadata(run_id=run_id, manifest_path=manifest_path)
