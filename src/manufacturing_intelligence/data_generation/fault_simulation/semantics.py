"""Asset disposition and statistical semantics for fault simulation outputs."""

from __future__ import annotations

from typing import Any

JsonRecord = dict[str, Any]


def compute_asset_dispositions(
    machine_ids: frozenset[str],
    faults: list[JsonRecord],
    failures: list[JsonRecord],
    reliability: list[JsonRecord],
) -> dict[str, int]:
    """Partition assets into disjoint healthy, faulty-not-failed, and failed counts."""
    failed = {str(row["machine_id"]) for row in failures}
    faulted = {str(row["machine_id"]) for row in faults}
    faulty_not_failed = faulted - failed
    healthy = machine_ids - failed - faulted
    censored = sum(1 for row in reliability if bool(row["right_censored"]))
    uncensored = sum(1 for row in reliability if not bool(row["right_censored"]))
    if len(reliability) != len(machine_ids):
        raise ValueError("reliability row count must match asset count")
    return {
        "healthy_asset_count": len(healthy),
        "faulty_non_failed_asset_count": len(faulty_not_failed),
        "failed_asset_count": len(failed),
        "right_censored_observation_count": censored,
        "uncensored_observation_count": uncensored,
    }


def reconcile_disposition_counts(asset_count: int, dispositions: dict[str, int]) -> None:
    total = (
        dispositions["healthy_asset_count"]
        + dispositions["faulty_non_failed_asset_count"]
        + dispositions["failed_asset_count"]
    )
    if total != asset_count:
        raise ValueError("asset disposition counts must sum to asset_count")
    if dispositions["failed_asset_count"] != dispositions["uncensored_observation_count"]:
        raise ValueError("failed assets must match uncensored reliability rows")
    if (
        dispositions["right_censored_observation_count"]
        + dispositions["uncensored_observation_count"]
        != asset_count
    ):
        raise ValueError("censored + uncensored must equal asset count")
