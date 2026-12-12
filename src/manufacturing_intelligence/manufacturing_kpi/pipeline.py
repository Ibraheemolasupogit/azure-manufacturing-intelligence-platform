"""Manufacturing KPI pipeline orchestration."""

from __future__ import annotations

import csv
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from manufacturing_intelligence.common.exceptions import PipelineExecutionError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.manufacturing_kpi.config import (
    ManufacturingKpiConfig,
    load_manufacturing_kpi_config,
)
from manufacturing_intelligence.manufacturing_kpi.definitions import (
    KPI_DEFINITION_VERSION,
    METRIC_STATUS_MEASURED,
    METRIC_STATUS_NULL,
)
from manufacturing_intelligence.manufacturing_kpi.engine import (
    MachineKpiRecord,
    aggregate_line_kpis,
    aggregate_plant_kpis,
    compute_machine_kpis,
    observe_portfolio_without_time_evidence,
)
from manufacturing_intelligence.manufacturing_kpi.io import (
    GovernedProductionRecord,
    load_production_events,
)
from manufacturing_intelligence.manufacturing_kpi.manifest import write_manifest
from manufacturing_intelligence.manufacturing_kpi.run_identity import kpi_run_id
from manufacturing_intelligence.manufacturing_kpi.synthetic_time_evidence import (
    build_synthetic_time_evidence,
)
from manufacturing_intelligence.manufacturing_kpi.time_evidence import (
    load_time_evidence,
    serialise_time_evidence,
)
from manufacturing_intelligence.manufacturing_kpi.time_windows import parse_utc_timestamp


@dataclass(frozen=True)
class ManufacturingKpiResult:
    run_id: str
    output_directory: Path
    machine_record_count: int


def run_manufacturing_kpi(
    config_path: Path | None = None,
    *,
    output_directory: Path | None = None,
    overwrite: bool | None = None,
) -> ManufacturingKpiResult:
    config = load_manufacturing_kpi_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    allow_overwrite = config.paths.overwrite if overwrite is None else overwrite
    if out_dir.exists() and any(out_dir.iterdir()) and not allow_overwrite:
        raise PipelineExecutionError(
            f"Output directory is not empty: {out_dir}. Pass overwrite=True to replace."
        )
    if allow_overwrite and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    events = load_production_events(config.paths.production_events_path)
    windowed_events = _filter_events_to_windows(events, config)
    input_hashes = {
        "production_events": sha256_file(config.paths.production_events_path),
    }
    time_evidence_path = out_dir / "production_time_evidence.jsonl"
    if config.generate_synthetic_time_evidence:
        synthetic_rows = []
        for window in config.reporting_windows:
            synthetic_rows.extend(
                build_synthetic_time_evidence(
                    windowed_events,
                    reporting_window_id=window.window_id,
                    window_start_utc=window.start_utc,
                    window_end_utc=window.end_utc,
                    shift_templates=config.shift_templates,
                    default_shift=config.default_shift,
                )
            )
        time_evidence_path.write_text(serialise_time_evidence(synthetic_rows), encoding="utf-8")
        time_rows = synthetic_rows
    elif config.paths.time_evidence_path is not None:
        time_rows = load_time_evidence(config.paths.time_evidence_path)
        shutil.copy2(config.paths.time_evidence_path, time_evidence_path)
        input_hashes["time_evidence"] = sha256_file(config.paths.time_evidence_path)
    else:
        time_rows = []
        time_evidence_path.write_text("", encoding="utf-8")
    input_hashes["time_evidence_output"] = sha256_file(time_evidence_path)

    run_id = kpi_run_id(config, {k: v for k, v in input_hashes.items() if v})
    machine_records = compute_machine_kpis(windowed_events, time_rows)
    if config.include_portfolio_quantity_only_machines:
        covered = {record.machine_id for record in machine_records}
        for row in observe_portfolio_without_time_evidence(windowed_events, "portfolio_observed"):
            if row.machine_id not in covered:
                machine_records.append(row)
    line_records = aggregate_line_kpis(machine_records)
    plant_records = aggregate_plant_kpis(machine_records)
    validation_report = _build_validation_report(machine_records, line_records, plant_records)

    machine_path = out_dir / "machine_kpi_records.jsonl"
    line_path = out_dir / "line_kpi_records.jsonl"
    plant_path = out_dir / "plant_kpi_records.jsonl"
    report_path = out_dir / "kpi_validation_report.json"
    dashboard_path = out_dir / "dashboard_tables" / "machine_kpi_summary.csv"

    _write_jsonl(machine_path, [item.to_mapping() for item in machine_records])
    _write_jsonl(line_path, line_records)
    _write_jsonl(plant_path, plant_records)
    report_path.write_text(
        json.dumps(validation_report, indent=2, sort_keys=True), encoding="utf-8"
    )
    _write_dashboard_csv(dashboard_path, machine_records)

    artefact_paths = {
        "machine_kpi_records": machine_path,
        "line_kpi_records": line_path,
        "plant_kpi_records": plant_path,
        "kpi_validation_report": report_path,
        "production_time_evidence": time_evidence_path,
        "machine_kpi_dashboard_table": dashboard_path,
    }
    write_manifest(
        config,
        run_id=run_id,
        input_hashes=input_hashes,
        machine_count=len(machine_records),
        artefact_paths=artefact_paths,
        output_directory=out_dir,
    )
    return ManufacturingKpiResult(
        run_id=run_id,
        output_directory=out_dir,
        machine_record_count=len(machine_records),
    )


def _filter_events_to_windows(
    events: list[GovernedProductionRecord],
    config: ManufacturingKpiConfig,
) -> list[GovernedProductionRecord]:
    if not config.reporting_windows:
        return events
    windows = config.reporting_windows
    global_start = min(parse_utc_timestamp(window.start_utc) for window in windows)
    global_end = max(parse_utc_timestamp(window.end_utc) for window in windows)
    filtered = []
    for record in events:
        timestamp = parse_utc_timestamp(record.event.event_timestamp)
        if global_start <= timestamp < global_end:
            filtered.append(record)
    return filtered


def _build_validation_report(
    machine_records: list[MachineKpiRecord],
    line_records: list[dict[str, object]],
    plant_records: list[dict[str, object]],
) -> dict[str, object]:
    null_oee = sum(1 for item in machine_records if item.oee.oee_status == METRIC_STATUS_NULL)
    measured_oee = sum(
        1 for item in machine_records if item.oee.oee_status == METRIC_STATUS_MEASURED
    )
    reason_counts: dict[str, int] = {}
    for item in machine_records:
        for code in item.oee.reason_codes:
            reason_counts[code] = reason_counts.get(code, 0) + 1
    return {
        "kpi_definition_version": KPI_DEFINITION_VERSION,
        "machine_record_count": len(machine_records),
        "line_record_count": len(line_records),
        "plant_record_count": len(plant_records),
        "oee_measured_count": measured_oee,
        "oee_null_count": null_oee,
        "null_reason_counts": dict(sorted(reason_counts.items())),
        "formula_identities": {
            "oee": "availability * performance * quality",
            "availability": "run_time_seconds / planned_production_seconds",
            "performance": "ideal_cycle_time_seconds * total_units / run_time_seconds",
            "quality": "accepted_units / produced_units",
        },
        "aggregation_policy": {
            "line": "ratio_of_sums",
            "plant": "ratio_of_sums_portfolio",
            "forbidden": "unweighted_mean_of_machine_oee_percentages",
        },
    }


def _write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True))
            handle.write("\n")


def _write_dashboard_csv(path: Path, machine_records: list[MachineKpiRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "reporting_window_id",
        "plant_id",
        "production_line_id",
        "machine_id",
        "produced_quantity",
        "accepted_quantity",
        "rejected_quantity",
        "oee",
        "availability",
        "performance",
        "quality",
        "oee_status",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in machine_records:
            writer.writerow(
                {
                    "reporting_window_id": item.reporting_window_id,
                    "plant_id": item.plant_id,
                    "production_line_id": item.production_line_id,
                    "machine_id": item.machine_id,
                    "produced_quantity": item.quantities.produced,
                    "accepted_quantity": item.quantities.accepted,
                    "rejected_quantity": item.quantities.rejected,
                    "oee": item.oee.oee,
                    "availability": item.oee.availability.value,
                    "performance": item.oee.performance.value,
                    "quality": item.oee.quality.value,
                    "oee_status": item.oee.oee_status,
                }
            )
