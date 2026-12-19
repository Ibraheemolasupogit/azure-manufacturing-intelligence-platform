"""Temporal and asset alignment for vertical slice anchors."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, cast

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.industrial_vertical_slice.evidence import (
    observation_instant_matches,
)
from manufacturing_intelligence.industrial_vertical_slice.upstream import VerifiedUpstream


@dataclass(frozen=True)
class SliceAnchor:
    machine_id: str
    plant_id: str
    line_id: str
    observation_time: str
    sensor_event_id: str
    selection_reason: str


@dataclass(frozen=True)
class AlignmentReport:
    anchor: SliceAnchor
    kpi_alignment: str
    kpi_notes: str
    failure_risk_alignment: str
    failure_risk_notes: str
    timestamp_order_valid: bool
    cross_machine_rejections: list[str]


def _parse_ts(value: str) -> datetime:
    return cast(datetime, pd.Timestamp(value).to_pydatetime())


def select_deterministic_anchor(
    upstream: VerifiedUpstream,
    telemetry_path: Path,
    anomaly_scores_path: Path,
    anomaly_manifest_path: Path,
    *,
    prefer_kpi_machine_ids: set[str] | None = None,
) -> SliceAnchor:
    manifest = json.loads(anomaly_manifest_path.read_text(encoding="utf-8"))
    partition = manifest.get("chronological_partition", {})
    eval_start = partition.get("evaluation_start")
    eval_end = partition.get("evaluation_end")
    if not eval_start or not eval_end:
        raise DataContractError("Anomaly manifest missing evaluation partition bounds")

    telemetry = pd.read_json(telemetry_path, lines=True)
    scores = pd.read_json(anomaly_scores_path, lines=True)
    operational = scores[scores["scoring_regime"] == "operational"].copy()
    if operational.empty:
        raise DataContractError("No operational anomaly scores available for slice anchor")

    merged = operational.merge(
        telemetry[
            [
                "sensor_event_id",
                "machine_id",
                "plant_id",
                "line_id",
                "timestamp",
            ]
        ],
        on="sensor_event_id",
        how="inner",
    )
    merged["timestamp"] = pd.to_datetime(merged["timestamp"], utc=True)
    start = pd.Timestamp(eval_start, tz="UTC")
    end = pd.Timestamp(eval_end, tz="UTC")
    in_eval = merged[(merged["timestamp"] >= start) & (merged["timestamp"] <= end)]
    if in_eval.empty:
        raise DataContractError("No operational scores in anomaly evaluation window")

    flagged = in_eval[in_eval["combined_operational_flag"] == True]  # noqa: E712
    pool = flagged if not flagged.empty else in_eval
    if prefer_kpi_machine_ids:
        with_kpi = pool[pool["machine_id"].astype(str).isin(prefer_kpi_machine_ids)]
        if not with_kpi.empty:
            pool = with_kpi
    candidates = pool.sort_values(
        by=["machine_id", "timestamp", "sensor_event_id"],
        ascending=True,
    )
    row = candidates.iloc[0]
    used_flagged = bool(row["combined_operational_flag"])
    kpi_pref = (
        prefer_kpi_machine_ids is not None and str(row["machine_id"]) in prefer_kpi_machine_ids
    )
    if kpi_pref and used_flagged:
        reason = "first_flagged_operational_score_with_kpi_coverage_in_eval_window"
    elif kpi_pref:
        reason = "first_operational_score_with_kpi_coverage_in_eval_window"
    elif used_flagged:
        reason = "first_operational_anomaly_flag_in_eval_window"
    else:
        reason = "first_operational_score_in_eval_window_no_flag"
    return SliceAnchor(
        machine_id=str(row["machine_id"]),
        plant_id=str(row["plant_id"]),
        line_id=str(row["line_id"]),
        observation_time=pd.Timestamp(row["timestamp"]).strftime("%Y-%m-%dT%H:%M:%SZ"),
        sensor_event_id=str(row["sensor_event_id"]),
        selection_reason=reason,
    )


def build_alignment_report(
    anchor: SliceAnchor,
    *,
    kpi_record: dict[str, Any] | None,
    reporting_window: dict[str, str] | None,
    failure_prediction_rows: list[dict[str, Any]],
    telemetry_rows: list[dict[str, Any]],
) -> AlignmentReport:
    rejections: list[str] = []
    times: list[datetime] = [_parse_ts(anchor.observation_time)]
    for row in telemetry_rows:
        times.append(_parse_ts(str(row["timestamp"])))
    if reporting_window and reporting_window.get("end_utc"):
        times.append(_parse_ts(str(reporting_window["end_utc"])))
    for row in failure_prediction_rows:
        ot = row.get("observation_time")
        if ot is None:
            continue
        if not observation_instant_matches(anchor.observation_time, ot):
            continue
        times.append(_parse_ts(str(ot)))
        if str(row.get("machine_id")) != anchor.machine_id:
            rejections.append(f"failure_risk_machine_mismatch:{row.get('machine_id')}")

    order_valid = times == sorted(times)

    if kpi_record is None:
        kpi_alignment = "missing"
        kpi_notes = "No machine KPI record for anchor asset"
    elif reporting_window:
        kpi_alignment = "contextual_aggregate"
        kpi_notes = (
            "KPI reporting window "
            f"{reporting_window.get('start_utc')}..{reporting_window.get('end_utc')} "
            "aggregates production over interval; not point-in-time with telemetry observation"
        )
    else:
        kpi_alignment = "partial"
        kpi_notes = "KPI present without explicit reporting window metadata"

    if not failure_prediction_rows:
        fr_alignment = "missing"
        fr_notes = (
            "No prospective failure-risk prediction rows in evaluation partition "
            "(CI profile suppresses held-out scoring; advisory only if present)"
        )
    else:
        matching = [
            r
            for r in failure_prediction_rows
            if str(r.get("machine_id")) == anchor.machine_id
            and observation_instant_matches(anchor.observation_time, r.get("observation_time"))
        ]
        if matching:
            fr_alignment = "point_aligned"
            fr_notes = "Prediction row matches anchor machine and observation time"
        else:
            fr_alignment = "partial"
            fr_notes = "Failure-risk rows exist but none match anchor machine/time"

    return AlignmentReport(
        anchor=anchor,
        kpi_alignment=kpi_alignment,
        kpi_notes=kpi_notes,
        failure_risk_alignment=fr_alignment,
        failure_risk_notes=fr_notes,
        timestamp_order_valid=order_valid,
        cross_machine_rejections=rejections,
    )
