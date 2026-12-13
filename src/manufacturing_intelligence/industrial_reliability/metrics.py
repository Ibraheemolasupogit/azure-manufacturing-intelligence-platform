"""Exposure-based reliability metrics with explicit suppression."""

from __future__ import annotations

from typing import Any

import numpy as np

from manufacturing_intelligence.industrial_reliability.cohort import ReliabilityEpisode
from manufacturing_intelligence.industrial_reliability.time_utils import hours_between


def audit_operational_exposure(episodes: list[ReliabilityEpisode]) -> dict[str, Any]:
    """Classify whether M04 operational_exposure_hours can support incidence denominators."""
    per_episode: list[dict[str, Any]] = []
    observation_window_total = 0.0
    operational_exposure_total = 0.0
    calendar_time_at_risk_total = 0.0
    flags: set[str] = set()

    for item in episodes:
        window_hours = hours_between(item.observation_start, item.observation_end)
        observation_window_total += window_hours
        operational_exposure_total += item.operational_exposure_hours
        calendar_time_at_risk_total += item.calendar_duration_hours
        episode_flags: list[str] = []
        if item.operational_exposure_hours > window_hours + 1e-6:
            episode_flags.append("operational_exposure_exceeds_observation_window")
            flags.add("operational_exposure_exceeds_observation_window")
        if item.event_observed and (
            item.operational_exposure_hours > item.calendar_duration_hours + 1e-6
        ):
            episode_flags.append("operational_exposure_exceeds_failure_time_at_risk")
            flags.add("operational_exposure_exceeds_failure_time_at_risk")
        per_episode.append(
            {
                "machine_id": item.machine_id,
                "observation_window_hours": window_hours,
                "calendar_time_at_risk_hours": item.calendar_duration_hours,
                "operational_exposure_hours": item.operational_exposure_hours,
                "flags": episode_flags,
            }
        )

    if operational_exposure_total > observation_window_total + 1e-6:
        flags.add("cohort_operational_exposure_exceeds_combined_calendar_windows")

    justified = not flags
    suppression_reason = None if justified else "operational_exposure_not_justified"
    if flags:
        suppression_reason = "operational_exposure_not_justified:" + ",".join(sorted(flags))

    return {
        "operational_exposure_justified": justified,
        "operational_exposure_suppression_reason": suppression_reason,
        "observation_window_hours_total": observation_window_total,
        "calendar_time_at_risk_hours_total": calendar_time_at_risk_total,
        "operational_exposure_hours_total": operational_exposure_total,
        "per_episode": per_episode,
        "upstream_note": (
            "operational_exposure_hours is authored by M04 fault_simulation; "
            "M09 does not rescale or impute operational hours."
        ),
    }


def summarize_maintenance_metrics(
    episodes: list[ReliabilityEpisode],
    maintenance_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    failures = sum(1 for item in episodes if item.event_observed)
    exposure_audit = audit_operational_exposure(episodes)
    exposure = float(exposure_audit["operational_exposure_hours_total"])
    calendar_at_risk = float(exposure_audit["calendar_time_at_risk_hours_total"])

    incidence = None
    incidence_reason = None
    if exposure_audit["operational_exposure_justified"] and exposure > 0:
        incidence = failures / exposure
    elif exposure <= 0:
        incidence_reason = "zero_operational_exposure"
    else:
        incidence_reason = exposure_audit["operational_exposure_suppression_reason"]

    calendar_incidence = None
    if calendar_at_risk > 0 and failures > 0:
        calendar_incidence = failures / calendar_at_risk

    mtbf = None
    mtbf_reason = "single_episode_per_asset_non_recurrent"
    mttr = None
    mttr_reason: str | None = "insufficient_corrective_repair_episodes"
    mttr_provenance: str | None = None
    repair_durations = [
        float(row["downtime_minutes"]) / 60.0
        for row in maintenance_rows
        if str(row.get("event_type", "")).lower() == "corrective"
        and row.get("downtime_minutes") not in (None, "")
    ]
    if len(repair_durations) >= 2:
        mttr = float(np.mean(repair_durations))
        mttr_reason = None
        mttr_provenance = (
            "Mean downtime_minutes on maintenance_events.jsonl rows with "
            "event_type=corrective (synthetic simulator restoration interval)."
        )

    return {
        "observed_failure_incidence_per_operational_hour": incidence,
        "incidence_suppression_reason": incidence_reason,
        "observed_first_failure_incidence_per_calendar_hour_at_risk": calendar_incidence,
        "calendar_incidence_note": (
            "Denominator is sum of calendar hours at risk per episode "
            "(failure time or administrative censor); distinct from operational exposure."
        ),
        "exposure_audit": exposure_audit,
        "mtbf_hours": mtbf,
        "mtbf_suppression_reason": mtbf_reason,
        "mttf_hours": None,
        "mttf_note": "First-failure episodic cohort; MTTF not pooled across assets here.",
        "mttr_hours": mttr,
        "mttr_suppression_reason": mttr_reason,
        "mttr_provenance": mttr_provenance,
        "corrective_repair_count": len(repair_durations),
        "hazard_function_note": "Hazard reported via fitted survival models only.",
        "total_operational_exposure_hours": exposure,
        "total_calendar_time_at_risk_hours": calendar_at_risk,
        "failure_count": failures,
    }
