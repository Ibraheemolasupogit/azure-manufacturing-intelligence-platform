from __future__ import annotations

import json
from pathlib import Path

import pytest

from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.data_generation.catalog import build_catalog
from manufacturing_intelligence.data_generation.schemas import SCHEMA_VERSION, SCHEMAS
from manufacturing_intelligence.domain import (
    INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
    RAW_DATASET_SCHEMA_VERSION,
)
from manufacturing_intelligence.domain.conventions import SUPPORTED_RAW_SCHEMA_VERSIONS
from manufacturing_intelligence.domain.entities import (
    ProductionEvent,
    QualityObservation,
    TelemetryReading,
    parse_timestamp_utc,
)
from manufacturing_intelligence.domain.factory_reference import (
    portfolio_machine_for_factory,
)
from manufacturing_intelligence.domain.hierarchy import build_asset_hierarchy
from manufacturing_intelligence.domain.identifiers import machine_belongs_to_line
from manufacturing_intelligence.domain.logical_contracts import FailureEvent, FaultObservation
from manufacturing_intelligence.domain.measurements import measurement_in_range
from manufacturing_intelligence.domain.registry import assert_raw_schema_compatibility
from manufacturing_intelligence.domain.validation import (
    validate_default_smoke_catalog,
    validate_raw_dataset_file,
    validate_registry_metadata,
)


@pytest.fixture
def raw_dir() -> Path:
    return project_root() / "data" / "raw"


def test_contract_versions_align_with_raw_schema() -> None:
    assert INDUSTRIAL_DOMAIN_CONTRACT_VERSION == "1.0.0"
    assert RAW_DATASET_SCHEMA_VERSION == SCHEMA_VERSION
    assert RAW_DATASET_SCHEMA_VERSION in SUPPORTED_RAW_SCHEMA_VERSIONS
    assert validate_registry_metadata() == []
    assert assert_raw_schema_compatibility() == []


def test_smoke_catalog_hierarchy_is_coherent() -> None:
    assert validate_default_smoke_catalog() == []


def test_asset_hierarchy_derives_from_catalog() -> None:
    catalog = build_catalog(
        plant_count=1,
        lines_per_plant=1,
        machines_per_line=1,
        product_count=1,
        material_count=1,
        warehouse_count=1,
        supplier_count=1,
        customer_segments=("automotive_oem",),
        regions=("north",),
    )
    hierarchy = build_asset_hierarchy(catalog)
    assert len(hierarchy.plants) == 1
    assert hierarchy.machine_ids() == frozenset({"MACH-01-01-01"})


def test_machine_hierarchy_validator_boundary() -> None:
    assert machine_belongs_to_line("MACH-01-01-01", "LINE-01-01", "PLANT-01")
    assert not machine_belongs_to_line("MACH-01-02-01", "LINE-01-01", "PLANT-01")


def test_telemetry_reading_valid_and_invalid() -> None:
    valid = {
        "sensor_event_id": "EH-000001",
        "timestamp": "2026-01-01T02:00:00Z",
        "plant_id": "PLANT-01",
        "line_id": "LINE-01-01",
        "machine_id": "MACH-01-01-01",
        "sensor_id": "SENS-MACH-01-01-01-VIBRATION",
        "sensor_type": "vibration",
        "measurement": 5.5,
        "measurement_unit": "mm_s",
        "warning_threshold": 6.5,
        "critical_threshold": 8.0,
        "threshold_status": "normal",
        "runtime_hours": 1.0,
        "service_hours_since_maintenance": 80.0,
        "degradation_index": 0.5,
        "operating_mode": "production",
        "maintenance_state": "normal",
    }
    entity, issues = TelemetryReading.from_mapping(valid)
    assert entity is not None
    assert issues == []

    invalid = {**valid, "measurement_unit": "celsius"}
    _, bad_issues = TelemetryReading.from_mapping(invalid)
    assert any(issue.code == "INVALID_UNIT" for issue in bad_issues)


def test_production_event_quantity_invariant() -> None:
    record = {
        "event_id": "PE-000001",
        "event_timestamp": "2026-01-01T08:00:00Z",
        "plant_id": "PLANT-01",
        "production_line_id": "LINE-01-01",
        "machine_id": "MACH-01-01-01",
        "product_id": "PROD-001",
        "production_order_id": "PO-001",
        "batch_id": "BATCH-001",
        "shift_id": "SHIFT-A",
        "planned_quantity": 100,
        "produced_quantity": 90,
        "accepted_quantity": 80,
        "rejected_quantity": 5,
        "cycle_time_seconds": 42.0,
        "target_cycle_time_seconds": 40,
        "downtime_duration_minutes": 10,
        "event_type": "production_run",
        "operating_status": "running",
    }
    _, issues = ProductionEvent.from_mapping(record)
    assert any(issue.code == "INVALID_QUANTITY_RELATIONSHIP" for issue in issues)


def test_quality_observation_derived_result() -> None:
    record = {
        "inspection_id": "QC-000001",
        "inspection_timestamp": "2026-01-01T09:00:00Z",
        "plant_id": "PLANT-01",
        "line_id": "LINE-01-01",
        "machine_id": "MACH-01-01-01",
        "batch_id": "BATCH-001",
        "product_id": "PROD-001",
        "quality_metric": "diameter_mm",
        "sample_size": 10,
        "defective_units": 0,
        "measured_value": 12.5,
        "lower_specification_limit": 12.0,
        "upper_specification_limit": 13.0,
        "inspection_result": "fail",
        "defect_category": "",
        "severity": "none",
    }
    _, issues = QualityObservation.from_mapping(record)
    assert any(issue.code == "INVALID_DERIVED_FIELD" for issue in issues)


def test_committed_raw_industrial_datasets_pass_domain_validation(raw_dir: Path) -> None:
    for dataset in ("equipment_health", "production_events", "quality_checks"):
        schema = SCHEMAS[dataset]
        issues = validate_raw_dataset_file(raw_dir / schema.filename, dataset)
        assert issues == [], issues


def test_timestamp_parser_accepts_z_suffix() -> None:
    parsed = parse_timestamp_utc("2026-01-01T02:00:00Z")
    assert parsed is not None
    assert parsed.tzinfo is not None


def test_measurement_range_boundary() -> None:
    assert measurement_in_range("vibration", 0.0)
    assert not measurement_in_range("vibration", 1000.0)


def test_factory_reference_mapping_is_optional() -> None:
    assert portfolio_machine_for_factory("MX-001") == "MACH-01-01-01"
    assert portfolio_machine_for_factory("UNKNOWN") is None


def test_logical_contracts_reject_invalid_confidence() -> None:
    with pytest.raises(ValueError, match="confidence"):
        FaultObservation(
            contract_version=INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
            fault_id="FLT-1",
            observed_at="2026-01-01T00:00:00Z",
            machine_id="MACH-01-01-01",
            sensor_id=None,
            fault_class="sensor_fault",
            description="test",
            confidence=1.5,
        )


def test_logical_failure_contract_version() -> None:
    with pytest.raises(ValueError, match="contract version"):
        FailureEvent(
            contract_version="0.0.1",
            failure_id="FAIL-1",
            failed_at="2026-01-01T00:00:00Z",
            machine_id="MACH-01-01-01",
            component_id=None,
            failure_mode="bearing",
            severity="major",
            downtime_minutes=10,
        )


def test_machine_readable_contract_manifest_exists() -> None:
    manifest = project_root() / "data" / "contracts" / "industrial_domain_contract.v1.json"
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["contract_version"] == INDUSTRIAL_DOMAIN_CONTRACT_VERSION
