"""Temporal boundary tests for M04 point label semantics (UPGRADE-M04B)."""

from __future__ import annotations

import pytest

from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.data_generation.fault_simulation.engine import (
    generate_fault_scenarios,
)
from manufacturing_intelligence.data_generation.fault_simulation.label_temporal import (
    derive_point_label_temporal_semantics,
)

_WINDOW_END = "2026-06-14T23:00:00Z"
_EVENT = "2026-06-10T10:00:00Z"


def _derive(observation_time: str) -> object:
    return derive_point_label_temporal_semantics(
        observation_time=observation_time,
        prediction_time=observation_time,
        observation_window_end=_WINDOW_END,
        failure_in_window=True,
        event_time=_EVENT,
    )


def test_failure_before_prediction_time_not_observed() -> None:
    sem = _derive("2026-06-09T08:00:00Z")
    assert sem.failure_observed_by_prediction_time is False
    assert sem.right_censored is False
    assert sem.time_to_failure_hours is not None and sem.time_to_failure_hours > 0
    assert sem.label_available_time == _EVENT


def test_failure_exactly_at_prediction_time_observed() -> None:
    sem = _derive(_EVENT)
    assert sem.failure_observed_by_prediction_time is True
    assert sem.time_to_failure_hours == 0.0
    assert sem.label_available_time == _EVENT


def test_failure_after_prediction_time_future_ttf_not_negative_horizon() -> None:
    """Pre-failure rows are not prospective horizon-negative labels (M05/M10)."""
    sem = _derive("2026-06-08T02:00:00Z")
    assert sem.failure_observed_by_prediction_time is False
    assert sem.label_available_time == _EVENT


def test_failure_exactly_at_window_end_still_pre_event() -> None:
    sem = derive_point_label_temporal_semantics(
        observation_time="2026-06-14T22:00:00Z",
        prediction_time="2026-06-14T22:00:00Z",
        observation_window_end=_WINDOW_END,
        failure_in_window=True,
        event_time="2026-06-15T01:00:00Z",
    )
    assert sem.failure_observed_by_prediction_time is False
    assert sem.label_available_time == "2026-06-15T01:00:00Z"


def test_failure_beyond_simulation_window_is_failure_in_window_only() -> None:
    """Event after window end is not represented on failing-asset point rows in-engine."""
    sem = derive_point_label_temporal_semantics(
        observation_time="2026-06-14T20:00:00Z",
        prediction_time="2026-06-14T20:00:00Z",
        observation_window_end=_WINDOW_END,
        failure_in_window=False,
        event_time="",
    )
    assert sem.failure_observed_by_prediction_time is False
    assert sem.right_censored is True


def test_complete_follow_up_without_failure_window_censored() -> None:
    sem = derive_point_label_temporal_semantics(
        observation_time="2026-06-05T08:00:00Z",
        prediction_time="2026-06-05T08:00:00Z",
        observation_window_end=_WINDOW_END,
        failure_in_window=False,
        event_time="",
    )
    assert sem.failure_observed_by_prediction_time is False
    assert sem.right_censored is True
    assert sem.label_available_time == _WINDOW_END


def test_censoring_before_window_end_defers_negative_label() -> None:
    observation = "2026-06-05T08:00:00Z"
    sem = derive_point_label_temporal_semantics(
        observation_time=observation,
        prediction_time=observation,
        observation_window_end=_WINDOW_END,
        failure_in_window=False,
        event_time="",
    )
    assert sem.label_available_time > observation


def test_label_availability_for_observed_failure() -> None:
    sem = _derive("2026-06-11T12:00:00Z")
    assert sem.failure_observed_by_prediction_time is True
    assert sem.label_available_time == _EVENT


def test_prediction_time_must_equal_observation_time() -> None:
    with pytest.raises(ValueError, match="prediction_time"):
        derive_point_label_temporal_semantics(
            observation_time="2026-06-01T00:00:00Z",
            prediction_time="2026-06-01T01:00:00Z",
            observation_window_end=_WINDOW_END,
            failure_in_window=False,
            event_time="",
        )


def test_pre_failure_labels_do_not_mark_failure_observed(tmp_path) -> None:
    generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_local.yaml",
        output_dir=tmp_path / "labels-time",
        overwrite=True,
    )
    labels = _read_jsonl(tmp_path / "labels-time" / "ground_truth_labels.jsonl")
    for row in labels:
        event_time = str(row.get("event_time") or "")
        if event_time and str(row["observation_time"]) < event_time:
            assert row["failure_observed_by_prediction_time"] is False
            assert str(row["label_available_time"]) >= event_time


def test_post_maintenance_recovery_without_failure_observed(tmp_path) -> None:
    generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_scenario_coverage.yaml",
        output_dir=tmp_path / "pm",
        overwrite=True,
    )
    labels = _read_jsonl(tmp_path / "pm" / "ground_truth_labels.jsonl")
    pm = [row for row in labels if row["recovery_indicator"] is True]
    assert pm, "expected preventive-maintenance recovery rows"
    for row in pm:
        assert row["failure_observed_by_prediction_time"] is False
        assert row["right_censored"] is True


def test_no_misnamed_horizon_field_in_schema() -> None:
    from manufacturing_intelligence.data_generation.fault_simulation.schemas import FAULT_SCHEMAS

    fields = FAULT_SCHEMAS["ground_truth_labels"].fields
    assert "failure_occurred_in_horizon" not in fields
    assert "failure_observed_by_prediction_time" in fields


def _read_jsonl(path) -> list[dict[str, object]]:
    import json

    rows: list[dict[str, object]] = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows
