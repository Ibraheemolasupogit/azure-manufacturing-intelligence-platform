"""Parse synthetic fault timestamps to analysis hours."""

from __future__ import annotations

from datetime import datetime


def parse_utc_timestamp(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def hours_between(start: str, end: str) -> float:
    if not start or not end:
        raise ValueError("missing timestamp for hour calculation")
    delta = parse_utc_timestamp(end) - parse_utc_timestamp(start)
    return delta.total_seconds() / 3600.0
