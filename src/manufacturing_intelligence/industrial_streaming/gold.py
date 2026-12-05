"""Curated gold industrial data products (observable telemetry only)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from manufacturing_intelligence.features.guards import assert_features_exclude_ground_truth
from manufacturing_intelligence.industrial_streaming.contract import StreamingEventType

GOLD_SCHEMA_VERSION = "1.0.0"
GROUND_TRUTH_COLUMNS = frozenset(
    {
        "is_anomalous",
        "label_id",
        "fault_class",
        "time_to_failure_hours",
        "failed_during_window",
        "ground_truth",
    }
)


@dataclass(frozen=True)
class GoldProducts:
    telemetry_path: Path
    production_summary_path: Path
    quality_summary_path: Path
    asset_counts_path: Path
    freshness_path: Path


def build_gold_products(
    accepted_silver: list[dict[str, Any]],
    *,
    profile_version: str,
    reference_time: str,
) -> tuple[GoldProducts, dict[str, Any]]:
    telemetry_rows = _telemetry_rows(accepted_silver)
    production_summary = _production_summary(accepted_silver)
    quality_summary = _quality_summary(accepted_silver)
    asset_counts = _asset_counts(accepted_silver)
    freshness = _freshness(
        accepted_silver, reference_time=reference_time, profile_version=profile_version
    )
    for column in telemetry_rows[0].keys() if telemetry_rows else []:
        assert column not in GROUND_TRUTH_COLUMNS
    assert_features_exclude_ground_truth(list(telemetry_rows[0].keys()) if telemetry_rows else [])
    products = GoldProducts(
        telemetry_path=Path("observable_telemetry.jsonl"),
        production_summary_path=Path("production_summary.json"),
        quality_summary_path=Path("quality_summary.json"),
        asset_counts_path=Path("asset_event_counts.json"),
        freshness_path=Path("freshness_indicators.json"),
    )
    metadata = {
        "gold_schema_version": GOLD_SCHEMA_VERSION,
        "telemetry_row_count": len(telemetry_rows),
        "production_event_count": production_summary["event_count"],
        "quality_event_count": quality_summary["event_count"],
        "distinct_assets": len(asset_counts["assets"]),
    }
    payload = {
        "products": products,
        "telemetry_rows": telemetry_rows,
        "production_summary": production_summary,
        "quality_summary": quality_summary,
        "asset_counts": asset_counts,
        "freshness": freshness,
        "metadata": metadata,
    }
    return products, payload


def write_gold_products(output_directory: Path, payload: dict[str, Any]) -> dict[str, Path]:
    gold_dir = output_directory / "gold"
    gold_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "observable_telemetry": gold_dir / "observable_telemetry.jsonl",
        "production_summary": gold_dir / "production_summary.json",
        "quality_summary": gold_dir / "quality_summary.json",
        "asset_event_counts": gold_dir / "asset_event_counts.json",
        "freshness_indicators": gold_dir / "freshness_indicators.json",
    }
    with paths["observable_telemetry"].open("w", encoding="utf-8") as handle:
        for row in payload["telemetry_rows"]:
            handle.write(json.dumps(row, sort_keys=True))
            handle.write("\n")
    paths["production_summary"].write_text(
        json.dumps(payload["production_summary"], indent=2, sort_keys=True),
        encoding="utf-8",
    )
    paths["quality_summary"].write_text(
        json.dumps(payload["quality_summary"], indent=2, sort_keys=True),
        encoding="utf-8",
    )
    paths["asset_event_counts"].write_text(
        json.dumps(payload["asset_counts"], indent=2, sort_keys=True),
        encoding="utf-8",
    )
    paths["freshness_indicators"].write_text(
        json.dumps(payload["freshness"], indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return paths


def _telemetry_rows(accepted_silver: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for record in accepted_silver:
        if record["event_type"] != StreamingEventType.EQUIPMENT_TELEMETRY.value:
            continue
        payload = dict(record["payload"])
        payload["timestamp"] = record["event_timestamp"]
        if "sensor_event_id" not in payload:
            payload["sensor_event_id"] = record["event_id"].removeprefix("EVT-TEL-")
        rows.append(payload)
    rows.sort(key=lambda item: (item.get("timestamp", ""), item.get("sensor_event_id", "")))
    return rows


def _production_summary(accepted_silver: list[dict[str, Any]]) -> dict[str, Any]:
    events = [
        record
        for record in accepted_silver
        if record["event_type"] == StreamingEventType.PRODUCTION_EVENT.value
    ]
    produced = sum(int(record["payload"].get("produced_quantity", 0)) for record in events)
    accepted_qty = sum(int(record["payload"].get("accepted_quantity", 0)) for record in events)
    return {
        "event_count": len(events),
        "total_produced_quantity": produced,
        "total_accepted_quantity": accepted_qty,
        "rejected_quantity": produced - accepted_qty,
    }


def _quality_summary(accepted_silver: list[dict[str, Any]]) -> dict[str, Any]:
    events = [
        record
        for record in accepted_silver
        if record["event_type"] == StreamingEventType.QUALITY_OBSERVATION.value
    ]
    passes = sum(1 for record in events if record["payload"].get("inspection_result") == "pass")
    fails = sum(1 for record in events if record["payload"].get("inspection_result") == "fail")
    return {
        "event_count": len(events),
        "pass_count": passes,
        "fail_count": fails,
        "inspection_pass_rate": (passes / len(events)) if events else None,
    }


def _asset_counts(accepted_silver: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, dict[str, int]] = {}
    for record in accepted_silver:
        asset_id = str(record["asset_id"])
        bucket = counts.setdefault(
            asset_id,
            {"equipment_telemetry": 0, "production_event": 0, "quality_observation": 0, "total": 0},
        )
        event_type = str(record["event_type"])
        if event_type in bucket:
            bucket[event_type] += 1
        bucket["total"] += 1
    return {
        "assets": [
            {"asset_id": asset_id, **metrics} for asset_id, metrics in sorted(counts.items())
        ]
    }


def _freshness(
    accepted_silver: list[dict[str, Any]],
    *,
    reference_time: str,
    profile_version: str,
) -> dict[str, Any]:
    if not accepted_silver:
        return {
            "profile_version": profile_version,
            "reference_time": reference_time,
            "latest_event_timestamp": None,
            "event_time_lag_seconds": None,
            "completeness_ratio": 0.0,
        }
    latest = max(record["event_timestamp"] for record in accepted_silver)
    latest_dt = datetime.fromisoformat(latest.replace("Z", "+00:00"))
    reference_dt = datetime.fromisoformat(reference_time.replace("Z", "+00:00"))
    lag_seconds = int((reference_dt.astimezone(UTC) - latest_dt.astimezone(UTC)).total_seconds())
    expected_types = {
        StreamingEventType.EQUIPMENT_TELEMETRY.value,
        StreamingEventType.PRODUCTION_EVENT.value,
        StreamingEventType.QUALITY_OBSERVATION.value,
    }
    present_types = {str(record["event_type"]) for record in accepted_silver}
    completeness = len(present_types & expected_types) / len(expected_types)
    return {
        "profile_version": profile_version,
        "reference_time": reference_time,
        "latest_event_timestamp": latest,
        "event_time_lag_seconds": max(0, lag_seconds),
        "completeness_ratio": completeness,
        "present_event_types": sorted(present_types),
    }
