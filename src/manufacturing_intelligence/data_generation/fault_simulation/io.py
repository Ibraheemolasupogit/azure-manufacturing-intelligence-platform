"""Manifest and dataset writers for fault simulation runs."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.data_generation.fault_simulation.config import FaultSimulationConfig
from manufacturing_intelligence.data_generation.fault_simulation.schemas import (
    FAULT_DATASET_SCHEMA_VERSION,
    FAULT_SCHEMAS,
    FAULT_SYNTHETIC_CLASSIFICATION,
    METADATA_FILENAMES,
)

JsonRecord = dict[str, Any]


@dataclass(frozen=True)
class GeneratedFaultDataset:
    dataset_name: str
    path: Path
    row_count: int
    sha256: str
    file_size_bytes: int


@dataclass(frozen=True)
class WrittenFaultRun:
    datasets: tuple[GeneratedFaultDataset, ...]
    manifest_path: Path
    summary_path: Path


def ensure_can_write(output_dir: Path, overwrite_enabled: bool) -> None:
    if output_dir.exists() and not output_dir.is_dir():
        raise DataContractError(f"Output path is not a directory: {output_dir}")
    expected = [output_dir / schema.filename for schema in FAULT_SCHEMAS.values()]
    expected.extend(output_dir / name for name in METADATA_FILENAMES)
    existing = [path for path in expected if path.exists()]
    if existing and not overwrite_enabled:
        paths = ", ".join(path.name for path in existing)
        raise DataContractError(
            "Fault generation would overwrite existing files. "
            f"Pass overwrite=True or --overwrite to replace: {paths}"
        )


def write_fault_run(
    output_dir: Path,
    config: FaultSimulationConfig,
    run_id: str,
    datasets: dict[str, list[JsonRecord]],
    statistics: dict[str, Any],
) -> WrittenFaultRun:
    generated = tuple(
        _write_jsonl(output_dir, FAULT_SCHEMAS[name], records) for name, records in datasets.items()
    )
    schema_path = _write_schema_metadata(output_dir, config)
    manifest_path = _write_manifest(output_dir, config, run_id, generated, schema_path, statistics)
    lineage_path = _write_lineage(output_dir, config, run_id, manifest_path, generated)
    summary_path = _write_summary(output_dir, config, run_id, generated, statistics, lineage_path)
    _ = lineage_path
    return WrittenFaultRun(
        datasets=generated,
        manifest_path=manifest_path,
        summary_path=summary_path,
    )


def _write_jsonl(
    output_dir: Path,
    schema: Any,
    records: list[JsonRecord],
) -> GeneratedFaultDataset:
    path = output_dir / schema.filename
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True))
            handle.write("\n")
    return GeneratedFaultDataset(
        dataset_name=schema.dataset_name,
        path=path,
        row_count=len(records),
        sha256=_sha256(path),
        file_size_bytes=path.stat().st_size,
    )


def _write_schema_metadata(output_dir: Path, config: FaultSimulationConfig) -> Path:
    path = output_dir / "fault_schema_metadata.json"
    payload = {
        "schema_version": FAULT_DATASET_SCHEMA_VERSION,
        "contract_version": config.contract_version,
        "synthetic_data_only": True,
        "synthetic_data_classification": FAULT_SYNTHETIC_CLASSIFICATION,
        "datasets": {
            name: {
                "dataset_name": schema.dataset_name,
                "schema_version": schema.schema_version,
                "filename": schema.filename,
                "file_format": schema.file_format,
                "primary_key": list(schema.primary_key),
                "fields": list(schema.fields),
                "timestamp_fields": list(schema.timestamp_fields),
                "logical_owner": schema.logical_owner,
                "synthetic_data_classification": FAULT_SYNTHETIC_CLASSIFICATION,
            }
            for name, schema in FAULT_SCHEMAS.items()
        },
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _write_manifest(
    output_dir: Path,
    config: FaultSimulationConfig,
    run_id: str,
    datasets: tuple[GeneratedFaultDataset, ...],
    schema_path: Path,
    statistics: dict[str, Any],
) -> Path:
    path = output_dir / "fault_generation_manifest.json"
    payload = {
        "run_id": run_id,
        "pipeline_name": "fault_scenario_generation",
        "profile_version": config.profile_version,
        "schema_version": FAULT_DATASET_SCHEMA_VERSION,
        "contract_version": config.contract_version,
        "software_version": "0.1.0",
        "random_seed": config.random_seed,
        "configuration_hash": _sha256(config.config_source_path),
        "configuration_path": _portable_path(config.config_source_path),
        "date_range": {
            "start_date": config.start_date.isoformat(),
            "end_date": config.end_date.isoformat(),
        },
        "timezone": config.timezone,
        "generation_mode": config.generation_mode,
        "generation_timestamp": config.generation_timestamp,
        "synthetic_data_only": True,
        "synthetic_data_classification": FAULT_SYNTHETIC_CLASSIFICATION,
        "output_root": _portable_path(output_dir),
        "parent_portfolio_unchanged": True,
        "statistics": statistics,
        "outputs": {
            dataset.dataset_name: {
                "path": _manifest_path(output_dir, dataset.path),
                "file_format": "jsonl",
                "row_count": dataset.row_count,
                "file_size_bytes": dataset.file_size_bytes,
                "sha256": dataset.sha256,
            }
            for dataset in datasets
        },
        "schema_metadata": {
            "path": _manifest_path(output_dir, schema_path),
            "sha256": _sha256(schema_path),
        },
        "status": "success",
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _write_lineage(
    output_dir: Path,
    config: FaultSimulationConfig,
    run_id: str,
    manifest_path: Path,
    datasets: tuple[GeneratedFaultDataset, ...],
) -> Path:
    path = output_dir / "fault_lineage.json"
    payload = {
        "run_id": run_id,
        "lineage_version": "1.0.0",
        "upstream": {
            "config": _portable_path(config.config_source_path),
            "catalog_source": "data_generation.catalog.build_catalog",
            "portfolio_raw_data": "unchanged",
        },
        "downstream_consumers": [
            "UPGRADE-M05 anomaly features",
            "UPGRADE-M09 reliability analytics",
            "UPGRADE-M10 predictive maintenance labels",
        ],
        "datasets": [
            {
                "dataset_name": dataset.dataset_name,
                "sha256": dataset.sha256,
                "path": _manifest_path(output_dir, dataset.path),
            }
            for dataset in datasets
        ],
        "manifest": {
            "path": _manifest_path(output_dir, manifest_path),
            "sha256": _sha256(manifest_path),
        },
        "synthetic_data_classification": FAULT_SYNTHETIC_CLASSIFICATION,
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _write_summary(
    output_dir: Path,
    config: FaultSimulationConfig,
    run_id: str,
    datasets: tuple[GeneratedFaultDataset, ...],
    statistics: dict[str, Any],
    lineage_path: Path,
) -> Path:
    path = output_dir / "fault_generation_summary.md"
    lines = [
        "# Fault Scenario Generation Summary",
        "",
        f"- Run ID: `{run_id}`",
        f"- Profile version: `{config.profile_version}`",
        f"- Random seed: `{config.random_seed}`",
        f"- Generation mode: `{config.generation_mode}`",
        f"- Lineage: `{lineage_path.name}`",
        "",
        "## Record counts",
        "",
    ]
    for key, value in statistics.items():
        if key == "fault_category_distribution":
            continue
        lines.append(f"- {key}: `{value}`")
    lines.extend(["", "### Fault category distribution", ""])
    distribution = statistics.get("fault_category_distribution", {})
    if isinstance(distribution, dict):
        for category, count in sorted(distribution.items()):
            lines.append(f"- {category}: {count}")
    lines.extend(
        [
            "",
            "| Dataset | Rows | SHA-256 |",
            "| --- | ---: | --- |",
        ]
    )
    for dataset in datasets:
        lines.append(f"| {dataset.dataset_name} | {dataset.row_count} | `{dataset.sha256}` |")
    lines.extend(
        [
            "",
            "Engineering-inspired simulation only — not validated physical equipment models.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _portable_path(path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(project_root()).as_posix()
    except ValueError:
        return resolved.as_posix()


def _manifest_path(output_dir: Path, path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(project_root()).as_posix()
    except ValueError:
        return resolved.relative_to(output_dir.resolve()).as_posix()
