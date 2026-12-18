"""Prospective failure-within-horizon labels with explicit censoring."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.common.exceptions import DataContractError


class ProspectiveLabel(StrEnum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    INDETERMINATE = "indeterminate"


class ExclusionReason(StrEnum):
    INCLUDED = "included"
    POST_FAILURE_NOT_AT_RISK = "post_failure_not_at_risk"
    RECOVERY_NOT_AT_RISK = "recovery_not_at_risk"
    INSUFFICIENT_FOLLOWUP = "insufficient_followup"
    IMMATURE_HORIZON = "immature_horizon"


@dataclass(frozen=True)
class HorizonLabelPolicy:
    prediction_horizon_hours: float
    observation_window_end: pd.Timestamp
    description: str

    def to_dict(self) -> dict[str, object]:
        return {
            "prediction_horizon_hours": self.prediction_horizon_hours,
            "observation_window_end": _iso(self.observation_window_end),
            "description": self.description,
        }


def build_machine_failure_context(reliability_rows: list[dict[str, object]]) -> pd.DataFrame:
    """Derive machine outcomes from M04 reliability episodes (not row-level labels)."""
    records: list[dict[str, object]] = []
    for row in reliability_rows:
        machine_id = str(row["machine_id"])
        failed = bool(row["failed_during_window"])
        event_time = str(row.get("event_time") or "")
        failure_time: pd.Timestamp | None = None
        if failed and event_time:
            failure_time = pd.Timestamp(event_time, tz="UTC")
        records.append(
            {
                "machine_id": machine_id,
                "simulation_right_censored": not failed,
                "machine_failure_time": failure_time,
            }
        )
    if not records:
        raise DataContractError("Reliability observations required for machine failure context")
    return pd.DataFrame.from_records(records)


def assign_prospective_labels(
    frame: pd.DataFrame,
    *,
    policy: HorizonLabelPolicy,
    machine_context: pd.DataFrame,
    prediction_time_field: str = "prediction_time",
    time_field: str = "observation_time",
) -> pd.DataFrame:
    """Label each scoring row with prospective failure-within-horizon outcome semantics."""
    result = frame.copy()
    if prediction_time_field not in result.columns:
        result[prediction_time_field] = result[time_field]
    context = machine_context.set_index("machine_id")
    horizon = pd.Timedelta(hours=policy.prediction_horizon_hours)
    labels: list[str] = []
    exclusions: list[str] = []
    maturity_times: list[pd.Timestamp | pd.NaT] = []
    for _, row in result.iterrows():
        machine_id = str(row["machine_id"])
        prediction = pd.Timestamp(row[prediction_time_field], tz="UTC")
        if bool(row.get("failure_observed_by_prediction_time", False)):
            labels.append(ProspectiveLabel.INDETERMINATE.value)
            exclusions.append(ExclusionReason.POST_FAILURE_NOT_AT_RISK.value)
            maturity_times.append(pd.NaT)
            continue
        if bool(row.get("recovery_indicator", False)):
            labels.append(ProspectiveLabel.INDETERMINATE.value)
            exclusions.append(ExclusionReason.RECOVERY_NOT_AT_RISK.value)
            maturity_times.append(pd.NaT)
            continue
        if machine_id not in context.index:
            labels.append(ProspectiveLabel.INDETERMINATE.value)
            exclusions.append(ExclusionReason.INSUFFICIENT_FOLLOWUP.value)
            maturity_times.append(pd.NaT)
            continue
        machine = context.loc[machine_id]
        failure_time = machine["machine_failure_time"]
        horizon_end = prediction + horizon
        if isinstance(failure_time, pd.Timestamp):
            if failure_time <= prediction:
                labels.append(ProspectiveLabel.INDETERMINATE.value)
                exclusions.append(ExclusionReason.POST_FAILURE_NOT_AT_RISK.value)
                maturity_times.append(pd.NaT)
                continue
            if failure_time <= horizon_end:
                labels.append(ProspectiveLabel.POSITIVE.value)
                exclusions.append(ExclusionReason.INCLUDED.value)
                maturity_times.append(failure_time)
                continue
            labels.append(ProspectiveLabel.NEGATIVE.value)
            exclusions.append(ExclusionReason.INCLUDED.value)
            maturity_times.append(horizon_end)
            continue
        if bool(machine["simulation_right_censored"]):
            if policy.observation_window_end >= horizon_end:
                labels.append(ProspectiveLabel.NEGATIVE.value)
                exclusions.append(ExclusionReason.INCLUDED.value)
                maturity_times.append(horizon_end)
            else:
                labels.append(ProspectiveLabel.INDETERMINATE)
                exclusions.append(ExclusionReason.INSUFFICIENT_FOLLOWUP.value)
                maturity_times.append(pd.NaT)
            continue
        labels.append(ProspectiveLabel.INDETERMINATE.value)
        exclusions.append(ExclusionReason.INSUFFICIENT_FOLLOWUP.value)
        maturity_times.append(pd.NaT)

    result["prospective_label"] = labels
    result["prospective_exclusion_reason"] = exclusions
    result["horizon_outcome_maturity_time"] = maturity_times
    result["prediction_horizon_hours"] = policy.prediction_horizon_hours
    result["failure_within_horizon"] = (
        result["prospective_label"] == ProspectiveLabel.POSITIVE.value
    )
    return result


def apply_training_cutoff(
    frame: pd.DataFrame,
    *,
    cutoff: pd.Timestamp,
    time_field: str = "observation_time",
) -> pd.DataFrame:
    """Drop rows whose horizon outcome is not mature by the partition cutoff."""
    result = frame.copy()
    observation = pd.to_datetime(result[time_field], utc=True)
    maturity = pd.to_datetime(result["horizon_outcome_maturity_time"], utc=True, errors="coerce")
    eligible = (
        (result["prospective_exclusion_reason"] == ExclusionReason.INCLUDED.value)
        & maturity.notna()
        & (maturity <= cutoff)
        & (observation <= cutoff)
    )
    result["training_eligible"] = eligible
    return result


def resolve_observation_window_end(
    *,
    explicit: str | None,
    manifest_path: str | None,
    labels: pd.DataFrame,
) -> pd.Timestamp:
    if explicit:
        return pd.Timestamp(explicit, tz="UTC")
    if manifest_path:
        import json
        from pathlib import Path

        payload = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
        date_range = payload.get("date_range", {})
        end_date = date_range.get("end_date")
        if end_date:
            return pd.Timestamp(f"{end_date}T23:00:00Z", tz="UTC")
    if "observation_time" in labels.columns:
        return pd.to_datetime(labels["observation_time"], utc=True).max()
    raise ValueError("Cannot resolve observation_window_end")


def _iso(value: pd.Timestamp) -> str:
    return str(value.isoformat()).replace("+00:00", "Z")
