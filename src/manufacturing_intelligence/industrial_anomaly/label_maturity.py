"""Anomaly evaluation label maturity (distinct from M04 survival label_available_time)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import pandas as pd  # type: ignore[import-untyped]


class AnomalyExclusionReason(StrEnum):
    """Why a scored row is excluded from anomaly metrics."""

    INCLUDED = "included"
    WARMUP = "feature_warmup"
    IMMATURE_CENSORED_NEGATIVE = "immature_censored_negative_before_window_end"
    OBSERVATION_AFTER_CUTOFF = "observation_after_evaluation_cutoff"
    MISSING_LABEL = "missing_ground_truth_label"
    SURVIVAL_LABEL_NOT_YET_AVAILABLE = "survival_label_available_time_after_observation"


@dataclass(frozen=True)
class AnomalyLabelMaturityPolicy:
    """Retrospective evaluation cutoff for matured is_anomalous labels."""

    evaluation_cutoff: pd.Timestamp
    observation_window_end: pd.Timestamp
    description: str

    def to_dict(self) -> dict[str, str]:
        return {
            "evaluation_cutoff": _iso(self.evaluation_cutoff),
            "observation_window_end": _iso(self.observation_window_end),
            "description": self.description,
        }


def resolve_observation_window_end(
    *,
    explicit: str | None,
    manifest_path: str | None,
    labels: pd.DataFrame,
) -> pd.Timestamp:
    """Resolve simulation window end for censored-negative maturity."""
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


def default_evaluation_cutoff(
    observation_window_end: pd.Timestamp,
    eval_partition_end: pd.Timestamp | None,
) -> pd.Timestamp:
    """Mature labels at the end of the simulation window (retrospective bounded eval)."""
    candidates = [observation_window_end]
    if eval_partition_end is not None:
        candidates.append(eval_partition_end)
    return max(candidates)


def apply_anomaly_label_maturity(
    frame: pd.DataFrame,
    policy: AnomalyLabelMaturityPolicy,
    *,
    time_field: str = "observation_time",
    ground_truth_field: str = "is_anomalous",
) -> pd.DataFrame:
    """Annotate rows with anomaly-specific maturity without changing scores or features."""
    result = frame.copy()
    obs = pd.to_datetime(result[time_field], utc=True)
    cutoff = policy.evaluation_cutoff
    window_end = policy.observation_window_end
    reasons: list[str] = []
    matured: list[bool] = []
    survival_available: list[bool] = []
    for index, row in result.iterrows():
        observation = obs.loc[index]
        reason, ok = _row_maturity(
            row, observation=observation, cutoff=cutoff, window_end=window_end
        )
        reasons.append(reason.value)
        matured.append(ok)
        lav = row.get("label_available_time")
        if pd.isna(lav) or lav == "":
            survival_available.append(False)
        else:
            lav_ts = pd.Timestamp(lav)
            if lav_ts.tzinfo is None:
                lav_ts = lav_ts.tz_localize("UTC")
            survival_available.append(lav_ts <= observation)
    result["anomaly_label_matured"] = matured
    result["anomaly_exclusion_reason"] = reasons
    result["survival_label_available_at_observation"] = survival_available
    if ground_truth_field in result.columns:
        result["ground_truth_frozen"] = result[ground_truth_field]
    return result


def _row_maturity(
    row: pd.Series,
    *,
    observation: pd.Timestamp,
    cutoff: pd.Timestamp,
    window_end: pd.Timestamp,
) -> tuple[AnomalyExclusionReason, bool]:
    if observation > cutoff:
        return AnomalyExclusionReason.OBSERVATION_AFTER_CUTOFF, False
    if bool(row.get("right_censored", False)):
        if cutoff >= window_end and observation <= window_end:
            return AnomalyExclusionReason.INCLUDED, True
        return AnomalyExclusionReason.IMMATURE_CENSORED_NEGATIVE, False
    anomalous = row.get("is_anomalous", None)
    if anomalous is None or (isinstance(anomalous, float) and pd.isna(anomalous)):
        return AnomalyExclusionReason.MISSING_LABEL, False
    return AnomalyExclusionReason.INCLUDED, True


def legacy_survival_label_eligible(frame: pd.DataFrame) -> pd.Series:
    """M05 pre-M05A rule (documented for attrition comparison only)."""
    required = {"observation_time", "label_available_time"}
    if not required.issubset(frame.columns):
        return pd.Series(False, index=frame.index)
    obs = pd.to_datetime(frame["observation_time"], utc=True)
    lav = pd.to_datetime(frame["label_available_time"], utc=True)
    return lav <= obs


def _iso(value: pd.Timestamp) -> str:
    return str(value.isoformat()).replace("+00:00", "Z")
