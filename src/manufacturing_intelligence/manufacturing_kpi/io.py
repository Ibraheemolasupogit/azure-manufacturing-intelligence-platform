"""Load governed production events for KPI computation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.domain.entities import ProductionEvent
from manufacturing_intelligence.manufacturing_kpi.definitions import REASON_DUPLICATE_EVENT
from manufacturing_intelligence.manufacturing_kpi.time_windows import parse_utc_timestamp


@dataclass(frozen=True)
class GovernedProductionRecord:
    event: ProductionEvent
    sort_key: tuple[str, str]


def load_production_events(path: Path) -> list[GovernedProductionRecord]:
    if not path.is_file():
        raise DataContractError(f"Production events file not found: {path}")
    seen_ids: set[str] = set()
    records: list[GovernedProductionRecord] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DataContractError(f"Invalid JSON in {path} line {line_number}: {exc}") from exc
        event, issues = ProductionEvent.from_mapping(payload)
        if event is None or issues:
            joined = "; ".join(issue.message for issue in issues)
            raise DataContractError(f"Contract violation {path} line {line_number}: {joined}")
        if event.event_id in seen_ids:
            raise DataContractError(
                f"{REASON_DUPLICATE_EVENT}: duplicate event_id {event.event_id} in {path}"
            )
        seen_ids.add(event.event_id)
        timestamp = parse_utc_timestamp(event.event_timestamp)
        sort_key = (timestamp.isoformat(), event.event_id)
        records.append(GovernedProductionRecord(event=event, sort_key=sort_key))
    records.sort(key=lambda item: item.sort_key)
    return records
