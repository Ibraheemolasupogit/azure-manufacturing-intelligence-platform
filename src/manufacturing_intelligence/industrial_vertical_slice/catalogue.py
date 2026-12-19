"""Build integrated evidence catalogue from verified upstream artefacts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_vertical_slice.alignment import SliceAnchor
from manufacturing_intelligence.industrial_vertical_slice.definitions import (
    CAPABILITY_STATUS,
)
from manufacturing_intelligence.industrial_vertical_slice.evidence import (
    EvidenceItem,
    catalogue_sort_key,
    evidence_id_from_parts,
    observation_instant_matches,
    record_checksum,
    validate_evidence_item,
)
from manufacturing_intelligence.industrial_vertical_slice.upstream import VerifiedUpstream


def telemetry_rows_for_anchor(telemetry_path: Path, anchor: SliceAnchor) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in telemetry_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if record.get("machine_id") == anchor.machine_id and str(
            record.get("timestamp", "")
        ).startswith(anchor.observation_time[:13]):
            rows.append(record)
    return sorted(rows, key=lambda r: (r.get("sensor_event_id", ""), r.get("timestamp", "")))


def build_evidence_catalogue(
    upstream: VerifiedUpstream,
    anchor: SliceAnchor,
    *,
    kpi_record: dict[str, Any] | None,
    reporting_window_id: str | None,
    failure_predictions: list[dict[str, Any]],
    failure_risk_eval_summary: dict[str, Any],
) -> list[EvidenceItem]:
    items: list[EvidenceItem] = []

    anomaly_scores_path = Path(
        str(upstream.anomaly_artefacts["operational_anomaly_scores"]["path"])
    )
    scores = pd.read_json(anomaly_scores_path, lines=True)
    anchor_scores = scores[scores["sensor_event_id"] == anchor.sensor_event_id]
    for _, row in anchor_scores.iterrows():
        record = row.to_dict()
        checksum = record_checksum(record)
        items.append(
            EvidenceItem(
                evidence_id=evidence_id_from_parts("anomaly", anchor.sensor_event_id, checksum),
                source_pipeline="industrial_anomaly",
                source_manifest_path=str(upstream.anomaly_manifest_path),
                source_run_id=upstream.anomaly_run_id,
                source_artefact_path=str(anomaly_scores_path),
                record_identifier=str(anchor.sensor_event_id),
                asset_identity={
                    "machine_id": anchor.machine_id,
                    "plant_id": anchor.plant_id,
                    "line_id": anchor.line_id,
                },
                event_time=anchor.observation_time,
                metric_name="combined_operational_anomaly_flag",
                metric_value=bool(record.get("combined_operational_flag")),
                units=None,
                evidence_checksum=checksum,
                capability_provenance=CAPABILITY_STATUS,
                validity_status="valid",
                statement_class="MODEL-INFERRED",
                missingness_notes=(
                    "Operational score only; batch_diagnostic columns excluded from pathway"
                ),
            )
        )

    for tel in telemetry_rows_for_anchor(upstream.telemetry_path, anchor):
        checksum = record_checksum(tel)
        items.append(
            EvidenceItem(
                evidence_id=evidence_id_from_parts(
                    "telemetry", str(tel.get("sensor_event_id")), checksum
                ),
                source_pipeline="synthetic_fault_generation",
                source_manifest_path=str(upstream.fault_manifest_path),
                source_run_id=upstream.fault_generation_run_id,
                source_artefact_path=str(upstream.telemetry_path),
                record_identifier=str(tel.get("sensor_event_id", "")),
                asset_identity={
                    "machine_id": str(tel.get("machine_id", "")),
                    "plant_id": str(tel.get("plant_id", "")),
                    "line_id": str(tel.get("line_id", "")),
                },
                event_time=str(tel.get("timestamp", "")),
                metric_name=f"{tel.get('sensor_type')}_measurement",
                metric_value=tel.get("measurement"),
                units=str(tel.get("measurement_unit", "")),
                evidence_checksum=checksum,
                capability_provenance="synthetic_fault_m04",
                validity_status="valid",
                statement_class="OBSERVED",
            )
        )

    if kpi_record is not None:
        checksum = record_checksum(kpi_record)
        items.append(
            EvidenceItem(
                evidence_id=evidence_id_from_parts(
                    "kpi", str(kpi_record.get("machine_id")), checksum
                ),
                source_pipeline="manufacturing_kpi",
                source_manifest_path=str(upstream.kpi_manifest_path),
                source_run_id=upstream.kpi_run_id,
                source_artefact_path=str(upstream.kpi_artefacts["machine_kpi_records"]["path"]),
                record_identifier=str(kpi_record.get("interval_id", kpi_record.get("machine_id"))),
                asset_identity={
                    "machine_id": str(kpi_record.get("machine_id", "")),
                    "plant_id": str(kpi_record.get("plant_id", "")),
                    "line_id": str(kpi_record.get("production_line_id", "")),
                },
                event_time=anchor.observation_time,
                metric_name="oee",
                metric_value=kpi_record.get("oee"),
                units="ratio",
                evidence_checksum=checksum,
                capability_provenance=str(kpi_record.get("evidence_class", "synthetic_assumed")),
                validity_status="partial",
                statement_class="OBSERVED",
                missingness_notes=(
                    f"Reporting window {reporting_window_id}; "
                    "aggregate contextual KPI not contemporaneous with telemetry instant"
                ),
            )
        )

    matched_predictions = [
        row
        for row in failure_predictions
        if str(row.get("machine_id")) == anchor.machine_id
        and observation_instant_matches(anchor.observation_time, row.get("observation_time"))
    ]
    if matched_predictions:
        for row in matched_predictions:
            checksum = record_checksum(row)
            prob = row.get("failure_risk_probability")
            items.append(
                EvidenceItem(
                    evidence_id=evidence_id_from_parts(
                        "failure_risk",
                        str(row.get("observation_time")),
                        checksum,
                    ),
                    source_pipeline="industrial_failure_risk",
                    source_manifest_path=str(upstream.failure_risk_manifest_path),
                    source_run_id=upstream.failure_risk_run_id,
                    source_artefact_path=str(
                        upstream.failure_risk_artefacts["failure_risk_predictions"]["path"]
                    ),
                    record_identifier=str(
                        row.get("sensor_event_id", row.get("observation_time", ""))
                    ),
                    asset_identity={"machine_id": anchor.machine_id},
                    event_time=str(row.get("observation_time", anchor.observation_time)),
                    metric_name="failure_risk_probability",
                    metric_value=prob,
                    units="uncalibrated_score",
                    evidence_checksum=checksum,
                    capability_provenance=CAPABILITY_STATUS,
                    validity_status="advisory_low_confidence",
                    statement_class="MODEL-INFERRED",
                    missingness_notes=(
                        "Score is not a calibrated production probability; "
                        "do not use as autonomous action trigger"
                    ),
                )
            )
    else:
        placeholder = {
            "evaluation_eligible_rows": failure_risk_eval_summary.get("evaluation_eligible_rows"),
            "anchor_machine_id": anchor.machine_id,
        }
        checksum = record_checksum(placeholder)
        items.append(
            EvidenceItem(
                evidence_id=evidence_id_from_parts("failure_risk", "missing", checksum),
                source_pipeline="industrial_failure_risk",
                source_manifest_path=str(upstream.failure_risk_manifest_path),
                source_run_id=upstream.failure_risk_run_id,
                source_artefact_path=str(
                    upstream.failure_risk_artefacts.get("failure_risk_predictions", {}).get(
                        "path",
                        upstream.failure_risk_manifest_path,
                    )
                ),
                record_identifier="failure_risk_eval_missing",
                asset_identity={"machine_id": anchor.machine_id},
                event_time=anchor.observation_time,
                metric_name="failure_risk_probability",
                metric_value=None,
                units="uncalibrated_score",
                evidence_checksum=checksum,
                capability_provenance=CAPABILITY_STATUS,
                validity_status="missing",
                statement_class="UNKNOWN",
                missingness_notes=(
                    "No prospective prediction row for anchor; CI cohort may suppress eval scoring"
                ),
            )
        )

    for item in items:
        validate_evidence_item(item)
    return sorted(items, key=catalogue_sort_key)


def machine_ids_in_kpi_artefact(kpi_artefact_path: Path) -> set[str]:
    if not kpi_artefact_path.is_file():
        return set()
    machine_ids: set[str] = set()
    for line in kpi_artefact_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        mid = record.get("machine_id")
        if mid:
            machine_ids.add(str(mid))
    return machine_ids


def load_machine_kpi(
    kpi_artefact_path: Path, machine_id: str, reporting_window_id: str | None
) -> dict[str, Any] | None:
    if not kpi_artefact_path.is_file():
        return None
    for line in kpi_artefact_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if record.get("machine_id") != machine_id:
            continue
        if reporting_window_id and record.get("reporting_window_id") != reporting_window_id:
            continue
        return cast(dict[str, Any], record)
    # fallback: first record for machine
    for line in kpi_artefact_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if record.get("machine_id") == machine_id:
            return cast(dict[str, Any], record)
    return None
