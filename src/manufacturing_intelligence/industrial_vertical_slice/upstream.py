"""Load and verify upstream pipeline manifests."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_vertical_slice.config import VerticalSliceConfig
from manufacturing_intelligence.industrial_vertical_slice.evidence import verify_artefact_checksum


@dataclass(frozen=True)
class VerifiedUpstream:
    anomaly_manifest_path: Path
    anomaly_run_id: str
    anomaly_artefacts: dict[str, dict[str, Any]]
    kpi_manifest_path: Path
    kpi_run_id: str
    kpi_artefacts: dict[str, dict[str, Any]]
    failure_risk_manifest_path: Path
    failure_risk_run_id: str
    failure_risk_artefacts: dict[str, dict[str, Any]]
    fault_manifest_path: Path
    fault_generation_run_id: str
    telemetry_path: Path
    telemetry_sha256: str
    fingerprints: dict[str, str]


def _manifest_run_id(manifest: dict[str, Any]) -> str:
    if "run_id" in manifest:
        return str(manifest["run_id"])
    analytical = manifest.get("analytical_evidence", {})
    if "run_id" in analytical:
        return str(analytical["run_id"])
    return "unknown"


def _load_verified_manifest(
    manifest_path: Path,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    if not manifest_path.is_file():
        raise DataContractError(f"Missing upstream manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if "artefacts" in manifest:
        artefacts = manifest["artefacts"]
    elif "analytical_evidence" in manifest:
        artefacts = manifest["analytical_evidence"].get("artefacts", {})
    else:
        raise DataContractError(f"Manifest missing artefacts: {manifest_path}")
    verified: dict[str, dict[str, Any]] = {}
    for name, meta in artefacts.items():
        verify_artefact_checksum(meta, name)
        verified[name] = meta
    return manifest, verified


def verify_upstream_sources(config: VerticalSliceConfig) -> VerifiedUpstream:
    anomaly_manifest = config.upstream.anomaly_output_directory / "anomaly_evaluation_manifest.json"
    kpi_manifest = (
        config.upstream.manufacturing_kpi_output_directory / "manufacturing_kpi_manifest.json"
    )
    failure_manifest = config.upstream.failure_risk_output_directory / "failure_risk_manifest.json"
    fault_manifest_path = config.upstream.fault_manifest_path

    anomaly_raw, anomaly_artefacts = _load_verified_manifest(anomaly_manifest)
    kpi_raw, kpi_artefacts = _load_verified_manifest(kpi_manifest)
    failure_raw, failure_artefacts = _load_verified_manifest(failure_manifest)

    if not fault_manifest_path.is_file():
        raise DataContractError(f"Missing fault generation manifest: {fault_manifest_path}")
    fault_manifest = json.loads(fault_manifest_path.read_text(encoding="utf-8"))
    fault_run = str(fault_manifest.get("run_id", fault_manifest.get("fault_run_id", "unknown")))

    telemetry_path = config.upstream.telemetry_path
    if not telemetry_path.is_file():
        raise DataContractError(f"Missing telemetry path: {telemetry_path}")
    telemetry_sha = sha256_file(telemetry_path)

    fingerprints = {
        "anomaly_manifest": sha256_file(anomaly_manifest),
        "manufacturing_kpi_manifest": sha256_file(kpi_manifest),
        "failure_risk_manifest": sha256_file(failure_manifest),
        "fault_manifest": sha256_file(fault_manifest_path),
        "telemetry": telemetry_sha,
    }

    return VerifiedUpstream(
        anomaly_manifest_path=anomaly_manifest,
        anomaly_run_id=_manifest_run_id(anomaly_raw),
        anomaly_artefacts=anomaly_artefacts,
        kpi_manifest_path=kpi_manifest,
        kpi_run_id=_manifest_run_id(kpi_raw),
        kpi_artefacts=kpi_artefacts,
        failure_risk_manifest_path=failure_manifest,
        failure_risk_run_id=_manifest_run_id(failure_raw),
        failure_risk_artefacts=failure_artefacts,
        fault_manifest_path=fault_manifest_path,
        fault_generation_run_id=fault_run,
        telemetry_path=telemetry_path,
        telemetry_sha256=telemetry_sha,
        fingerprints=fingerprints,
    )
