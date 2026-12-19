"""UPGRADE-M11A Release 1 integration assurance tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.industrial_vertical_slice.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_vertical_slice.human_review import validate_review_ledger
from manufacturing_intelligence.industrial_vertical_slice.pipeline import run_vertical_slice
from manufacturing_intelligence.industrial_vertical_slice.release1_assurance import (
    run_release1_assurance,
)
from tests.support.industrial_vertical_slice_fixtures import (
    write_integration_upstream,
    write_vertical_slice_test_config,
)


@pytest.fixture(scope="module")
def complete_evidence_output(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Lightweight complete-evidence integration fixture (no M10A artefacts required)."""
    root = tmp_path_factory.mktemp("m11a_complete")
    upstream = write_integration_upstream(root / "upstream", populate_failure_risk=True)
    config = write_vertical_slice_test_config(
        root,
        upstream,
        profile_version="2026.12-upgrade-m11a-integration-complete",
        populate_failure_risk=True,
        prefer_kpi_coverage=True,
    )
    result = run_release1_assurance(config, overwrite=True)
    return result.output_directory


def test_release1_complete_evidence_populated(complete_evidence_output: Path) -> None:
    catalogue_path = complete_evidence_output / "integrated_evidence_catalogue.json"
    catalogue = json.loads(catalogue_path.read_text())
    metrics = {item["metric_name"]: item for item in catalogue}
    assert "combined_operational_anomaly_flag" in metrics
    assert metrics["combined_operational_anomaly_flag"]["validity_status"] == "valid"
    kpi_items = [i for i in catalogue if i["metric_name"] == "oee"]
    assert kpi_items
    assert kpi_items[0]["validity_status"] in {"partial", "valid"}
    fr_items = [i for i in catalogue if i["metric_name"] == "failure_risk_probability"]
    assert len(fr_items) >= 2
    record_ids = {item["record_identifier"] for item in fr_items}
    assert len(record_ids) == len(fr_items)
    assert any(i["metric_value"] is not None for i in fr_items)
    assert all(i["validity_status"] == "advisory_low_confidence" for i in fr_items)
    diagnosis_path = complete_evidence_output / "structured_fault_diagnosis.json"
    diagnosis = json.loads(diagnosis_path.read_text())
    assert "prospective_failure_risk_prediction" not in diagnosis.get("missing_evidence", [])
    fr_symptoms = [
        s
        for s in diagnosis.get("observed_symptoms", [])
        if "Failure-risk advisory score for record" in s.get("description", "")
    ]
    assert len(fr_symptoms) == len(fr_items)
    limitations = diagnosis.get("confidence_limitations", [])
    assert not any("Synthetic CI evidence only" in str(item) for item in limitations)


def test_manifest_stable_after_simulated_review(
    complete_evidence_output: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    root = tmp_path_factory.mktemp("m11a_validate")
    upstream = write_integration_upstream(root / "upstream", populate_failure_risk=True)
    config = write_vertical_slice_test_config(
        root,
        upstream,
        profile_version="2026.12-upgrade-m11a-integration-complete",
        populate_failure_risk=True,
        prefer_kpi_coverage=True,
    )
    validate_existing_run(config, complete_evidence_output)


def test_simulated_review_ledger_binding(complete_evidence_output: Path) -> None:
    proposal_path = complete_evidence_output / "maintenance_proposal.json"
    validate_review_ledger(
        complete_evidence_output / "human_review_ledger.jsonl",
        proposal_path=proposal_path,
        require_simulated_label=True,
    )
    ledger = [
        json.loads(line)
        for line in (complete_evidence_output / "human_review_ledger.jsonl")
        .read_text()
        .splitlines()
        if line.strip()
    ]
    assert ledger[0]["simulated_reviewer"] is True


def test_stale_ledger_hash_rejected(complete_evidence_output: Path, tmp_path: Path) -> None:
    proposal = json.loads((complete_evidence_output / "maintenance_proposal.json").read_text())
    proposal["proposal_integrity_hash"] = "0" * 64
    tampered = tmp_path / "proposal.json"
    tampered.write_text(json.dumps(proposal), encoding="utf-8")
    with pytest.raises(DataContractError, match="Stale or mismatched"):
        validate_review_ledger(
            complete_evidence_output / "human_review_ledger.jsonl",
            proposal_path=tampered,
        )


def test_release1_assurance_preserves_primary_reviewed_ledger(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    root = tmp_path_factory.mktemp("m11a_ledger_guard")
    upstream = write_integration_upstream(root / "upstream", populate_failure_risk=True)
    config = write_vertical_slice_test_config(
        root,
        upstream,
        profile_version="2026.12-upgrade-m11a-integration-complete",
        populate_failure_risk=True,
        prefer_kpi_coverage=True,
    )
    first = run_release1_assurance(config, overwrite=True)
    primary_ledger = first.output_directory / "human_review_ledger.jsonl"
    preserved = primary_ledger.read_text(encoding="utf-8")
    second = run_release1_assurance(config, overwrite=True)
    assert primary_ledger.read_text(encoding="utf-8") == preserved
    assert second.output_directory.name.endswith("_acceptance_rerun")


def test_ci_partial_slice_missingness_recorded(tmp_path_factory: pytest.TempPathFactory) -> None:
    root = tmp_path_factory.mktemp("m11a_ci_partial")
    upstream = write_integration_upstream(root / "upstream", populate_failure_risk=False)
    config = write_vertical_slice_test_config(
        root,
        upstream,
        profile_version="2026.12-upgrade-m11-ci-integration",
        populate_failure_risk=False,
    )
    out = run_vertical_slice(config, overwrite=True).output_directory
    diagnosis = json.loads((out / "structured_fault_diagnosis.json").read_text())
    missing = diagnosis.get("missing_evidence", [])
    assert "prospective_failure_risk_prediction" in missing
