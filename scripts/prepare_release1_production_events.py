"""Derive governed production events for Release 1 demo from M10A fault telemetry."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from manufacturing_intelligence.manufacturing_kpi.io import load_production_events


def _machine_rng(machine_id: str, day: str, seed: int) -> int:
    digest = hashlib.sha256(f"{seed}|{machine_id}|{day}".encode()).hexdigest()
    return int(digest[:8], 16)


def build_events_from_telemetry(
    telemetry_path: Path,
    *,
    random_seed: int,
    shift_id: str = "20260101-S1",
) -> list[dict[str, object]]:
    by_machine_day: dict[tuple[str, str], dict[str, str]] = {}
    for line in telemetry_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        machine_id = str(row["machine_id"])
        ts = str(row["timestamp"])
        day = ts[:10]
        key = (machine_id, day)
        if key not in by_machine_day:
            by_machine_day[key] = row

    events: list[dict[str, object]] = []
    event_index = 1
    for (machine_id, day), ctx in sorted(by_machine_day.items()):
        plant_id = str(ctx["plant_id"])
        line_id = str(ctx["line_id"])
        rng = _machine_rng(machine_id, day, random_seed)
        planned = 80 + (rng % 40)
        rejected = rng % 8
        produced = planned - (rng % 12)
        if produced < rejected:
            produced = rejected + 10
        accepted = produced - rejected
        if accepted < 0:
            accepted = 0
            rejected = produced
        target_cycle = 52 + (rng % 15)
        line_suffix = line_id.replace("LINE-", "").replace("-", "")
        order_id = f"PO-{day.replace('-', '')}-{line_suffix}-1"
        events.append(
            {
                "event_id": f"PE-R1-{event_index:06d}",
                "event_timestamp": f"{day}T06:00:00Z",
                "plant_id": plant_id,
                "production_line_id": line_id,
                "machine_id": machine_id,
                "product_id": "PROD-002",
                "production_order_id": order_id,
                "batch_id": f"BATCH-{order_id}",
                "shift_id": shift_id,
                "planned_quantity": planned,
                "produced_quantity": produced,
                "accepted_quantity": accepted,
                "rejected_quantity": rejected,
                "cycle_time_seconds": float(target_cycle) + 0.5,
                "target_cycle_time_seconds": target_cycle,
                "downtime_duration_minutes": rng % 20,
                "event_type": "production_run",
                "operating_status": "running",
            }
        )
        event_index += 1
    return events


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare Release 1 production_events.jsonl")
    parser.add_argument(
        "--telemetry-path",
        type=Path,
        default=Path(".generated/failure_risk_m10a/fault/raw/instrumented_equipment_health.jsonl"),
    )
    parser.add_argument(
        "--fault-manifest-path",
        type=Path,
        default=Path(".generated/failure_risk_m10a/fault/raw/fault_generation_manifest.json"),
    )
    parser.add_argument(
        "--output-path",
        type=Path,
        default=Path(".generated/release1_demo/production_events.jsonl"),
    )
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    if not args.telemetry_path.is_file():
        raise SystemExit(f"Missing telemetry: {args.telemetry_path}")
    seed = 2026121610
    if args.fault_manifest_path.is_file():
        manifest = json.loads(args.fault_manifest_path.read_text(encoding="utf-8"))
        seed = int(manifest.get("random_seed", seed))

    if args.output_path.exists() and not args.overwrite:
        raise SystemExit(f"Output exists (pass --overwrite): {args.output_path}")

    events = build_events_from_telemetry(args.telemetry_path, random_seed=seed)
    args.output_path.parent.mkdir(parents=True, exist_ok=True)
    with args.output_path.open("w", encoding="utf-8") as handle:
        for record in events:
            handle.write(json.dumps(record, sort_keys=True) + "\n")

    load_production_events(args.output_path)
    machines = {str(e["machine_id"]) for e in events}
    print(
        f"Wrote {len(events)} production events for {len(machines)} machines -> {args.output_path}"
    )


if __name__ == "__main__":
    main()
