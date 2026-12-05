"""Point-in-time label temporal semantics for M04 ground-truth rows.

Prospective prediction-horizon targets (e.g. failure in (prediction_time, prediction_time + H])
are explicitly deferred to UPGRADE-M05/M10. M04 exposes observed-failure flags and
simulation-window censoring only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class PointLabelTemporalSemantics:
    """Derived temporal fields for one ground-truth label row."""

    failure_observed_by_prediction_time: bool
    right_censored: bool
    event_time: str
    time_to_failure_hours: float | None
    remaining_useful_life_hours: float | None
    label_available_time: str


def derive_point_label_temporal_semantics(
    *,
    observation_time: str,
    prediction_time: str,
    observation_window_end: str,
    failure_in_window: bool,
    event_time: str,
) -> PointLabelTemporalSemantics:
    """Compute M04 point labels from prediction time and known simulation outcomes.

    ``failure_observed_by_prediction_time`` is true when a failure exists in-window and
    ``prediction_time >= event_time``. It is **not** a prospective horizon-positive label.

    ``right_censored`` means the asset has no failure through ``observation_window_end``.
    Pre-failure rows on assets that eventually fail are not censored and must not be read
    as horizon-negative outcomes.

    ``label_available_time`` is when the exported label fields may be used for training or
    evaluation: window end for window-censored negatives, ``event_time`` when future
    failure time informs TTF/RUL or observed failure.
    """
    if prediction_time != observation_time:
        raise ValueError("M04 point labels require prediction_time == observation_time")

    censored = not failure_in_window
    exported_event = event_time if failure_in_window else ""

    if censored:
        label_available = (
            observation_window_end
            if _parse_ts(observation_window_end) >= _parse_ts(observation_time)
            else observation_time
        )
        return PointLabelTemporalSemantics(
            failure_observed_by_prediction_time=False,
            right_censored=True,
            event_time="",
            time_to_failure_hours=None,
            remaining_useful_life_hours=None,
            label_available_time=label_available,
        )

    assert exported_event
    failure_observed = prediction_time >= exported_event

    ttf: float | None
    rul: float | None
    if failure_observed:
        ttf = 0.0
        rul = 0.0
        label_available = exported_event
    else:
        delta = _hours_between(prediction_time, exported_event)
        ttf = max(0.0, delta) if delta is not None else None
        rul = ttf
        label_available = exported_event

    return PointLabelTemporalSemantics(
        failure_observed_by_prediction_time=failure_observed,
        right_censored=False,
        event_time=exported_event,
        time_to_failure_hours=ttf,
        remaining_useful_life_hours=rul,
        label_available_time=label_available,
    )


def _parse_ts(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def _hours_between(start: str, end: str) -> float | None:
    if not start or not end:
        return None
    delta_seconds = (_parse_ts(end) - _parse_ts(start)).total_seconds()
    return delta_seconds / 3600.0
