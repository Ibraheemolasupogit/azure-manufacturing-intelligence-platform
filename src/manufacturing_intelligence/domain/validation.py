"""High-level industrial contract validation helpers."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from manufacturing_intelligence.data_generation.catalog import EntityCatalog, build_catalog
from manufacturing_intelligence.data_generation.schemas import SCHEMAS
from manufacturing_intelligence.domain.entities import (
    ContractIssue,
    ProductionEvent,
    QualityObservation,
    TelemetryReading,
)
from manufacturing_intelligence.domain.hierarchy import validate_catalog_hierarchy
from manufacturing_intelligence.domain.registry import assert_raw_schema_compatibility

JsonRecord = dict[str, Any]


def validate_portfolio_catalog(catalog: EntityCatalog) -> list[ContractIssue]:
    return validate_catalog_hierarchy(catalog)


def validate_equipment_health_record(record: JsonRecord) -> list[ContractIssue]:
    _, issues = TelemetryReading.from_mapping(record)
    return issues


def validate_production_event_record(record: JsonRecord) -> list[ContractIssue]:
    _, issues = ProductionEvent.from_mapping(record)
    return issues


def validate_quality_observation_record(record: JsonRecord) -> list[ContractIssue]:
    _, issues = QualityObservation.from_mapping(record)
    return issues


def validate_raw_dataset_file(path: Path, dataset_name: str) -> list[ContractIssue]:
    """Validate all rows in a committed raw file using domain entities."""
    schema = SCHEMAS[dataset_name]
    if not path.is_file():
        return [
            ContractIssue(dataset_name, "file", "FILE_MISSING", f"missing raw file {path.name}")
        ]
    records = _load_records(path, schema.file_format)
    issues: list[ContractIssue] = []
    for index, record in enumerate(records, start=1):
        row_issues = _validate_row(dataset_name, record)
        for issue in row_issues:
            issues.append(
                ContractIssue(
                    entity=issue.entity,
                    field=f"row_{index}.{issue.field}",
                    code=issue.code,
                    message=issue.message,
                )
            )
    return issues


def validate_default_smoke_catalog() -> list[ContractIssue]:
    """Validate hierarchy for the default CI/smoke catalog dimensions."""
    catalog = build_catalog(
        plant_count=1,
        lines_per_plant=2,
        machines_per_line=2,
        product_count=4,
        material_count=4,
        warehouse_count=2,
        supplier_count=3,
        customer_segments=("automotive_oem", "industrial_distribution"),
        regions=("north", "south", "central", "west"),
    )
    return validate_portfolio_catalog(catalog)


def validate_registry_metadata() -> list[str]:
    return assert_raw_schema_compatibility()


def _validate_row(dataset_name: str, record: JsonRecord) -> list[ContractIssue]:
    if dataset_name == "equipment_health":
        return validate_equipment_health_record(record)
    if dataset_name == "production_events":
        return validate_production_event_record(record)
    if dataset_name == "quality_checks":
        return validate_quality_observation_record(record)
    return []


def _load_records(path: Path, file_format: str) -> list[JsonRecord]:
    if file_format == "jsonl":
        records: list[JsonRecord] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))
        return records
    if file_format == "csv":
        with path.open(encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    raise ValueError(f"unsupported file format {file_format}")
