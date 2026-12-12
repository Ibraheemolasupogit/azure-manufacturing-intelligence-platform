"""UTC time-window helpers (half-open intervals)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime


def parse_utc_timestamp(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def interval_seconds(start: datetime, end: datetime) -> float:
    return (end - start).total_seconds()


def overlaps_half_open(
    a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime
) -> bool:
    return a_start < b_end and b_start < a_end


def clip_half_open(
    inner_start: datetime,
    inner_end: datetime,
    outer_start: datetime,
    outer_end: datetime,
) -> tuple[datetime, datetime] | None:
    start = max(inner_start, outer_start)
    end = min(inner_end, outer_end)
    if start >= end:
        return None
    return start, end


def merge_half_open_intervals(
    intervals: Iterable[tuple[datetime, datetime]],
) -> list[tuple[datetime, datetime]]:
    sorted_intervals = sorted(intervals, key=lambda item: (item[0], item[1]))
    if not sorted_intervals:
        return []
    merged: list[tuple[datetime, datetime]] = [sorted_intervals[0]]
    for start, end in sorted_intervals[1:]:
        last_start, last_end = merged[-1]
        if start <= last_end:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    return merged


def merged_duration_seconds(intervals: Iterable[tuple[datetime, datetime]]) -> float:
    return sum(interval_seconds(start, end) for start, end in intervals)
