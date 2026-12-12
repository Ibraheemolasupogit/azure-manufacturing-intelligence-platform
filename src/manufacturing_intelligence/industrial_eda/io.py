"""Governed dataset loaders for industrial EDA."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.manufacturing_kpi.io import load_production_events


def file_provenance(path: Path) -> dict[str, Any]:
    return {
        "path": str(path),
        "sha256": sha256_file(path) if path.is_file() else None,
        "bytes": path.stat().st_size if path.is_file() else None,
    }


def load_production_dataframe(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    records = load_production_events(path)
    rows = [asdict(record.event) for record in records]
    frame = pd.DataFrame(rows)
    return frame, file_provenance(path)


def load_quality_checks(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    if not path.is_file():
        raise DataContractError(f"Quality checks file not found: {path}")
    frame = pd.read_csv(path)
    return frame, file_provenance(path)


def load_jsonl(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not path.is_file():
        raise DataContractError(f"JSONL file not found: {path}")
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DataContractError(f"Invalid JSONL {path} line {line_number}: {exc}") from exc
        if isinstance(payload, dict):
            rows.append(payload)
    return rows, file_provenance(path)


def load_optional_capability_summary(quality_directory: Path | None) -> dict[str, Any] | None:
    if quality_directory is None:
        return None
    candidate = quality_directory / "process_capability.csv"
    if not candidate.is_file():
        return None
    frame = pd.read_csv(candidate)
    manifest_path = quality_directory / "quality-manifest.json"
    manifest_sha = sha256_file(manifest_path) if manifest_path.is_file() else None
    return {
        "path": str(candidate),
        "sha256": sha256_file(candidate),
        "row_count": len(frame),
        "columns": list(frame.columns),
        "preview": frame.head(5).to_dict(orient="records"),
        "quality_manifest_path": str(manifest_path) if manifest_path.is_file() else None,
        "quality_manifest_sha256": manifest_sha,
    }


def load_optional_kpi_summary(kpi_directory: Path | None) -> dict[str, Any] | None:
    if kpi_directory is None:
        return None
    report = kpi_directory / "kpi_validation_report.json"
    if not report.is_file():
        return None
    payload = json.loads(report.read_text(encoding="utf-8"))
    return {
        "path": str(report),
        "sha256": sha256_file(report),
        "summary": payload,
    }
