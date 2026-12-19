"""UPGRADE-M12 industrial experimentation assurance tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.industrial_experimentation.analysis_rct import (
    analyze_rct,
    verify_no_treatment_leakage,
)
from manufacturing_intelligence.industrial_experimentation.config import (
    load_industrial_experimentation_config,
)
from manufacturing_intelligence.industrial_experimentation.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_experimentation.pipeline import (
    run_industrial_experimentation,
)
from manufacturing_intelligence.industrial_experimentation.policy_simulator import MachineOutcome
from manufacturing_intelligence.industrial_experimentation.randomization import assign_treatments


def test_randomization_reproducible_and_balanced(tmp_path: Path) -> None:
    first = assign_treatments(24, machines_per_cluster=1, random_seed=42)
    second = assign_treatments(24, machines_per_cluster=1, random_seed=42)
    assert [row.treatment_arm for row in first] == [row.treatment_arm for row in second]
    arms = [row.treatment_arm for row in first]
    assert 8 <= arms.count("revised_pm_policy") <= 16


def test_cluster_assignment_integrity() -> None:
    assignments = assign_treatments(8, machines_per_cluster=4, random_seed=7)
    by_cluster: dict[str, set[str]] = {}
    for row in assignments:
        by_cluster.setdefault(row.cluster_id, set()).add(row.treatment_arm)
    for arms in by_cluster.values():
        assert len(arms) == 1


def test_small_sample_suppression() -> None:
    config = load_industrial_experimentation_config(
        Path("configs/industrial_experimentation_ci.yaml")
    )
    tiny = [
        MachineOutcome(
            machine_id="MACH-EXP-0000",
            cluster_id="LINE-EXP-00",
            treatment_arm="baseline_pm_policy",
            assigned_policy="baseline_pm_policy",
            adhered_policy="baseline_pm_policy",
            operating_hours_observed=100.0,
            unplanned_downtime_hours=1.0,
            planned_maintenance_hours=1.0,
            maintenance_cost_currency=100.0,
            unplanned_failure_count=1,
            pm_visit_count=1,
            availability_ratio=0.9,
            censored_at_horizon=True,
        ),
        MachineOutcome(
            machine_id="MACH-EXP-0001",
            cluster_id="LINE-EXP-00",
            treatment_arm="revised_pm_policy",
            assigned_policy="revised_pm_policy",
            adhered_policy="revised_pm_policy",
            operating_hours_observed=100.0,
            unplanned_downtime_hours=0.5,
            planned_maintenance_hours=1.0,
            maintenance_cost_currency=90.0,
            unplanned_failure_count=0,
            pm_visit_count=1,
            availability_ratio=0.95,
            censored_at_horizon=True,
        ),
    ]
    result = analyze_rct(tiny, config)
    assert result["primary_outcome"]["status"] == "suppressed"


def test_treatment_leakage_rejected() -> None:
    outcomes = [
        MachineOutcome(
            machine_id="MACH-EXP-0000",
            cluster_id="LINE-EXP-00",
            treatment_arm="baseline_pm_policy",
            assigned_policy="revised_pm_policy",
            adhered_policy="revised_pm_policy",
            operating_hours_observed=100.0,
            unplanned_downtime_hours=1.0,
            planned_maintenance_hours=1.0,
            maintenance_cost_currency=100.0,
            unplanned_failure_count=1,
            pm_visit_count=1,
            availability_ratio=0.9,
            censored_at_horizon=True,
        )
    ]
    with pytest.raises(ValueError, match="leakage"):
        verify_no_treatment_leakage(outcomes)


def test_ci_pipeline_end_to_end(tmp_path: Path) -> None:
    out = tmp_path / "exp"
    result = run_industrial_experimentation(
        Path("configs/industrial_experimentation_ci.yaml"),
        output_directory=out,
        overwrite=True,
    )
    assert result.machine_count == 24
    rct = json.loads((out / "summaries" / "rct_analysis.json").read_text(encoding="utf-8"))
    primary = rct["primary_outcome"]
    assert primary["status"] == "available"
    diff = float(primary["mean_difference_treatment_minus_control"])
    assert diff < 0
    assert primary["ci_upper"] < 0
    perm = rct["permutation_inference"]
    assert perm["p_value"] < 0.05
    validate_existing_run(Path("configs/industrial_experimentation_ci.yaml"), out)


def test_tampered_manifest_rejected(tmp_path: Path) -> None:
    out = tmp_path / "exp"
    run_industrial_experimentation(
        Path("configs/industrial_experimentation_ci.yaml"),
        output_directory=out,
        overwrite=True,
    )
    manifest_path = out / "industrial_experimentation_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    artefacts = manifest["analytical_evidence"]["artefacts"]
    first_key = next(iter(artefacts))
    artefacts[first_key]["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    with pytest.raises(DataContractError, match="Checksum mismatch"):
        validate_existing_run(Path("configs/industrial_experimentation_ci.yaml"), out)


def test_counterfactual_consistency_intervention_reduces_hazard() -> None:
    config = load_industrial_experimentation_config(
        Path("configs/industrial_experimentation_ci.yaml")
    )
    assert (
        config.intervention_policy.failure_events_per_1000_operating_hours
        < config.baseline_policy.failure_events_per_1000_operating_hours
    )
