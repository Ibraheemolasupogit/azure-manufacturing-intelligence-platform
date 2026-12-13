"""Tests for industrial reliability survival, cohort and manifest assurance."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.industrial_reliability.cohort import (
    build_reliability_cohort,
    load_jsonl,
)
from manufacturing_intelligence.industrial_reliability.config import (
    load_industrial_reliability_config,
)
from manufacturing_intelligence.industrial_reliability.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_reliability.kaplan_meier import kaplan_meier_estimate
from manufacturing_intelligence.industrial_reliability.metrics import (
    audit_operational_exposure,
    summarize_maintenance_metrics,
)
from manufacturing_intelligence.industrial_reliability.pipeline import run_industrial_reliability
from manufacturing_intelligence.industrial_reliability.rul import conditional_rul_pilot
from manufacturing_intelligence.industrial_reliability.run_identity import reliability_run_id
from manufacturing_intelligence.industrial_reliability.weibull import (
    fit_weibull_right_censored,
    weibull_survival,
)


def test_kaplan_meier_reference_censored_mix() -> None:
    durations = np.array([1.0, 2.0, 3.0])
    events = np.array([1, 0, 1])
    km = kaplan_meier_estimate(durations, events, confidence_level=0.95)
    curve = {point["time_hours"]: point["survival"] for point in km["survival_curve"]}
    assert curve[1.0] == pytest.approx(2.0 / 3.0)
    assert curve[3.0] == pytest.approx(0.0)
    assert km["event_count"] == 2
    assert km["censored_count"] == 1


def test_kaplan_meier_event_ties() -> None:
    durations = np.array([2.0, 2.0, 4.0])
    events = np.array([1, 1, 0])
    km = kaplan_meier_estimate(durations, events)
    curve = {point["time_hours"]: point["survival"] for point in km["survival_curve"]}
    assert curve[2.0] == pytest.approx(1.0 / 3.0)


def test_kaplan_meier_rmst_reference() -> None:
    durations = np.array([1.0, 3.0])
    events = np.array([1, 0])
    km = kaplan_meier_estimate(durations, events, rmst_horizon=3.0)
    assert km["rmst_hours"] == pytest.approx(2.0)


def test_kaplan_meier_all_censored_reports_limitation() -> None:
    durations = np.array([3.0, 4.0])
    events = np.array([0, 0])
    km = kaplan_meier_estimate(durations, events)
    assert km["status"] == "available"
    assert km["median_survival_hours"] is None
    assert any(item["code"] == "no_events" for item in km["limitations"])


def test_weibull_suppressed_for_two_assets() -> None:
    durations = np.array([1.0, 2.0])
    events = np.array([1, 0])
    fit = fit_weibull_right_censored(durations, events)
    assert fit["status"] == "suppressed"
    assert fit["reason_code"] == "insufficient_independent_assets"


def test_weibull_likelihood_on_uncensored_sample() -> None:
    rng = np.random.default_rng(20261209)
    shape, scale = 1.8, 10.0
    samples = scale * rng.weibull(shape, size=40)
    events = np.ones_like(samples, dtype=int)
    fit = fit_weibull_right_censored(samples, events)
    assert fit["status"] == "available"
    assert fit["shape"] == pytest.approx(shape, rel=0.35)
    assert fit["scale"] == pytest.approx(scale, rel=0.35)


def test_conditional_survival_ratio() -> None:
    shape, scale = 2.0, 10.0
    landmark = 2.0
    horizon = 4.0
    s_t = weibull_survival(landmark, shape=shape, scale=scale)
    s_tu = weibull_survival(landmark + horizon, shape=shape, scale=scale)
    assert s_t is not None and s_tu is not None
    ratio = s_tu / s_t
    rng = np.random.default_rng(1)
    samples = scale * rng.weibull(shape, size=30)
    events = np.ones_like(samples, dtype=int)
    rul = conditional_rul_pilot(
        samples,
        events,
        landmark_hours=landmark,
        remaining_horizon_hours=horizon,
        confidence_level=0.95,
    )
    assert rul["status"] == "available"
    reported = rul["conditional_survival"][-1]["conditional_survival"]
    assert reported == pytest.approx(ratio, rel=0.05)


def test_cohort_rejects_duplicate_machine(tmp_path: Path) -> None:
    reliability = tmp_path / "reliability_observations.jsonl"
    reliability.write_text(
        "\n".join(
            [
                json.dumps(_reliability_row("M1", failed=True)),
                json.dumps(_reliability_row("M1", failed=False, observation_id="OBS-2")),
            ]
        ),
        encoding="utf-8",
    )
    failure = tmp_path / "failure_events.jsonl"
    failure.write_text(
        json.dumps(
            {
                "failure_id": "F1",
                "machine_id": "M1",
                "failure_mode": "bearing",
            }
        ),
        encoding="utf-8",
    )
    maintenance = tmp_path / "maintenance_events.jsonl"
    maintenance.write_text("", encoding="utf-8")
    with pytest.raises(DataContractError, match="Duplicate"):
        build_reliability_cohort(
            reliability_path=reliability,
            failure_events_path=failure,
            maintenance_events_path=maintenance,
            fault_manifest_path=None,
        )


def test_cohort_rejects_future_failure_timestamp(tmp_path: Path) -> None:
    reliability = tmp_path / "reliability_observations.jsonl"
    row = _reliability_row("M1", failed=True)
    row["event_time"] = "2026-01-10T00:00:00Z"
    row["observation_end"] = "2026-01-03T00:00:00Z"
    reliability.write_text(json.dumps(row), encoding="utf-8")
    failure = tmp_path / "failure_events.jsonl"
    failure.write_text(
        json.dumps({"failure_id": "F1", "machine_id": "M1", "failure_mode": "bearing"}),
        encoding="utf-8",
    )
    maintenance = tmp_path / "maintenance_events.jsonl"
    maintenance.write_text("", encoding="utf-8")
    with pytest.raises(DataContractError, match="after observation"):
        build_reliability_cohort(
            reliability_path=reliability,
            failure_events_path=failure,
            maintenance_events_path=maintenance,
            fault_manifest_path=None,
        )


def test_pipeline_ci_deterministic_run_id(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = Path(__file__).resolve().parents[2]
    config_path = repo / "configs" / "industrial_reliability_ci.yaml"
    out_dir = tmp_path / "rel_out"
    monkeypatch.chdir(repo)
    if not (repo / ".generated/ci/fault/raw/reliability_observations.jsonl").is_file():
        pytest.skip("CI fault artefacts not generated; run make generate-fault-ci")
    first = run_industrial_reliability(
        config_path,
        output_directory=out_dir,
        overwrite=True,
    )
    run_id_path = out_dir / "industrial_reliability_manifest.json"
    manifest_first = json.loads(run_id_path.read_text(encoding="utf-8"))
    second = run_industrial_reliability(
        config_path,
        output_directory=tmp_path / "rel_out_2",
        overwrite=True,
    )
    manifest_second = json.loads(
        (tmp_path / "rel_out_2" / "industrial_reliability_manifest.json").read_text(
            encoding="utf-8"
        )
    )
    assert first.run_id == second.run_id
    assert (
        manifest_first["analytical_evidence"]["input_hashes"]
        == manifest_second["analytical_evidence"]["input_hashes"]
    )


def test_validate_existing_run_detects_tampering(tmp_path: Path) -> None:
    repo = Path(__file__).resolve().parents[2]
    config_path = repo / "configs" / "industrial_reliability_ci.yaml"
    out_dir = tmp_path / "validated"
    if not (repo / ".generated/ci/fault/raw/reliability_observations.jsonl").is_file():
        pytest.skip("CI fault artefacts not generated")
    run_industrial_reliability(config_path, output_directory=out_dir, overwrite=True)
    validate_existing_run(config_path, out_dir)
    km_path = out_dir / "summaries" / "kaplan_meier.json"
    km_path.write_text(km_path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(DataContractError, match="Checksum mismatch"):
        validate_existing_run(config_path, out_dir)


def test_run_identity_stable() -> None:
    repo = Path(__file__).resolve().parents[2]
    config = load_industrial_reliability_config(repo / "configs" / "industrial_reliability_ci.yaml")
    hashes = {"a": "b"}
    assert reliability_run_id(config, hashes) == reliability_run_id(config, hashes)


def test_ci_operational_exposure_exceeds_calendar_windows() -> None:
    repo = Path(__file__).resolve().parents[2]
    reliability_path = repo / ".generated/ci/fault/raw/reliability_observations.jsonl"
    if not reliability_path.is_file():
        pytest.skip("CI fault artefacts not generated")
    episodes, _ = build_reliability_cohort(
        reliability_path=reliability_path,
        failure_events_path=repo / ".generated/ci/fault/raw/failure_events.jsonl",
        maintenance_events_path=repo / ".generated/ci/fault/raw/maintenance_events.jsonl",
        fault_manifest_path=None,
    )
    audit = audit_operational_exposure(episodes)
    assert audit["operational_exposure_justified"] is False
    assert audit["operational_exposure_hours_total"] == pytest.approx(288.0)
    assert audit["observation_window_hours_total"] == pytest.approx(142.0)
    metrics = summarize_maintenance_metrics(
        episodes,
        load_jsonl(repo / ".generated/ci/fault/raw/maintenance_events.jsonl"),
    )
    assert metrics["observed_failure_incidence_per_operational_hour"] is None
    assert metrics["incidence_suppression_reason"] is not None
    assert "operational_exposure_not_justified" in metrics["incidence_suppression_reason"]
    assert metrics["observed_first_failure_incidence_per_calendar_hour_at_risk"] == pytest.approx(
        1 / 73.0
    )


def test_eval_survival_risk_set_at_74_and_98_hours() -> None:
    repo = Path(__file__).resolve().parents[2]
    reliability_path = repo / ".generated/reliability_eval/fault/raw/reliability_observations.jsonl"
    if not reliability_path.is_file():
        pytest.skip("Reliability eval artefacts not generated")
    eval_root = repo / ".generated/reliability_eval/fault/raw"
    episodes, _ = build_reliability_cohort(
        reliability_path=reliability_path,
        failure_events_path=eval_root / "failure_events.jsonl",
        maintenance_events_path=eval_root / "maintenance_events.jsonl",
        fault_manifest_path=None,
    )
    durations = np.array([item.calendar_duration_hours for item in episodes], dtype=float)
    events = np.array([1 if item.event_observed else 0 for item in episodes], dtype=int)
    km = kaplan_meier_estimate(durations, events, rmst_horizon=72.0, survival_horizons=[72.0])
    assert km["event_count"] == 3
    assert km["censored_count"] == 9
    by_time = {row["time_hours"]: row for row in km["risk_table"]}
    assert by_time[74.0]["at_risk"] == 12
    assert by_time[74.0]["events"] == 1
    assert by_time[98.0]["at_risk"] == 11
    assert by_time[98.0]["events"] == 2
    assert by_time[167.0]["at_risk"] == 9
    assert by_time[167.0]["censored"] == 9
    curve = {point["time_hours"]: point["survival"] for point in km["survival_curve"]}
    assert curve[74.0] == pytest.approx(11.0 / 12.0)
    assert curve[98.0] == pytest.approx(9.0 / 12.0)
    assert km["survival_at_horizons"][0]["survival"] == pytest.approx(1.0)


def test_mttr_uses_corrective_maintenance_only(tmp_path: Path) -> None:
    reliability = tmp_path / "reliability_observations.jsonl"
    reliability.write_text(
        "\n".join(
            [
                json.dumps(_reliability_row("M1", failed=True)),
                json.dumps(_reliability_row("M2", failed=False, observation_id="OBS-2")),
            ]
        ),
        encoding="utf-8",
    )
    failure = tmp_path / "failure_events.jsonl"
    failure.write_text(
        json.dumps({"failure_id": "F1", "machine_id": "M1", "failure_mode": "bearing"}),
        encoding="utf-8",
    )
    maintenance = tmp_path / "maintenance_events.jsonl"
    maintenance.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "machine_id": "M1",
                        "event_type": "preventive",
                        "downtime_minutes": 240,
                    }
                ),
                json.dumps(
                    {
                        "machine_id": "M1",
                        "event_type": "corrective",
                        "downtime_minutes": 120,
                    }
                ),
                json.dumps(
                    {
                        "machine_id": "M2",
                        "event_type": "corrective",
                        "downtime_minutes": 180,
                    }
                ),
            ]
        ),
        encoding="utf-8",
    )
    episodes, _ = build_reliability_cohort(
        reliability_path=reliability,
        failure_events_path=failure,
        maintenance_events_path=maintenance,
        fault_manifest_path=None,
    )
    metrics = summarize_maintenance_metrics(episodes, load_jsonl(maintenance))
    assert metrics["mttr_hours"] == pytest.approx(2.5)
    assert metrics["corrective_repair_count"] == 2


def test_weibull_and_rul_report_exploratory_limitations() -> None:
    durations = np.array(
        [74.0, 98.0, 98.0, 167.0, 167.0, 167.0, 167.0, 167.0, 167.0, 167.0, 167.0, 167.0]
    )
    events = np.array([1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    fit = fit_weibull_right_censored(durations, events)
    assert fit["status"] == "available"
    assert fit["parameter_uncertainty"] is None
    codes = {item["code"] for item in fit["limitations"]}
    assert "parameter_uncertainty_unavailable" in codes
    assert "exploratory_small_sample" in codes
    rul = conditional_rul_pilot(
        durations,
        events,
        landmark_hours=2.0,
        remaining_horizon_hours=120.0,
        confidence_level=0.95,
    )
    assert rul["status"] == "available"
    assert rul["predictive_performance_evaluated"] is False
    rul_codes = {item["code"] for item in rul["limitations"]}
    assert "retrospective_full_cohort_fit" in rul_codes
    assert "horizon_beyond_observed_failures" in rul_codes
    assert rul["uncertainty"]["intervals_available"] is False


def test_exposure_not_equal_to_calendar_on_censored_episode() -> None:
    repo = Path(__file__).resolve().parents[2]
    reliability_path = repo / ".generated/ci/fault/raw/reliability_observations.jsonl"
    if not reliability_path.is_file():
        pytest.skip("CI fault artefacts not generated")
    episodes, _ = build_reliability_cohort(
        reliability_path=reliability_path,
        failure_events_path=repo / ".generated/ci/fault/raw/failure_events.jsonl",
        maintenance_events_path=repo / ".generated/ci/fault/raw/maintenance_events.jsonl",
        fault_manifest_path=None,
    )
    censored = [item for item in episodes if item.right_censored]
    assert censored
    assert censored[0].operational_exposure_hours >= 0
    assert censored[0].calendar_duration_hours > 0


def _reliability_row(
    machine_id: str,
    *,
    failed: bool,
    observation_id: str = "OBS-1",
) -> dict[str, object]:
    return {
        "observation_id": observation_id,
        "machine_id": machine_id,
        "observation_start": "2026-01-01T00:00:00Z",
        "observation_end": "2026-01-03T00:00:00Z",
        "prediction_time": "2026-01-01T00:00:00Z",
        "event_time": "2026-01-01T02:00:00Z" if failed else None,
        "failed_during_window": failed,
        "right_censored": not failed,
        "operational_exposure_hours": 40.0,
        "failure_id": "F1" if failed else None,
        "maintenance_count": 0,
    }
