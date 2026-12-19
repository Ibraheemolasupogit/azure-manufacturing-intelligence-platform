"""UPGRADE-M11 vertical slice safety and integration tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from manufacturing_intelligence.common.exceptions import ConfigurationError, DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_vertical_slice.alignment import (
    SliceAnchor,
    build_alignment_report,
)
from manufacturing_intelligence.industrial_vertical_slice.config import load_vertical_slice_config
from manufacturing_intelligence.industrial_vertical_slice.definitions import SIMULATED_REVIEWER_ID
from manufacturing_intelligence.industrial_vertical_slice.diagnosis import (
    StructuredDiagnosis,
    build_structured_diagnosis,
)
from manufacturing_intelligence.industrial_vertical_slice.evidence import (
    EvidenceItem,
    record_checksum,
)
from manufacturing_intelligence.industrial_vertical_slice.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_vertical_slice.human_review import append_review_decision
from manufacturing_intelligence.industrial_vertical_slice.pipeline import run_vertical_slice
from manufacturing_intelligence.industrial_vertical_slice.proposal import (
    MaintenanceProposal,
    build_maintenance_proposal,
)
from manufacturing_intelligence.industrial_vertical_slice.upstream import verify_upstream_sources
from tests.support.industrial_vertical_slice_fixtures import (
    write_integration_upstream,
    write_vertical_slice_test_config,
)


@pytest.fixture(scope="module")
def ci_slice_output(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("ivs_ci")
    upstream = write_integration_upstream(root / "upstream", populate_failure_risk=False)
    config = write_vertical_slice_test_config(
        root,
        upstream,
        profile_version="2026.12-upgrade-m11-ci-integration",
        populate_failure_risk=False,
    )
    out = root / "slice_out"
    result = run_vertical_slice(config, output_directory=out, overwrite=True)
    return result.output_directory


def test_integration_pipeline_and_validate(ci_slice_output: Path) -> None:
    validate_existing_run(None, ci_slice_output)
    diagnosis = json.loads((ci_slice_output / "structured_fault_diagnosis.json").read_text())
    proposal = json.loads((ci_slice_output / "maintenance_proposal.json").read_text())
    assert proposal["prohibited_autonomous_execution"] is True
    assert proposal["disposition"] == "pending_human_review"
    assert diagnosis["capability_status"] == "simulated_grounding_v1"


def test_a_well_grounded_anomaly_evidence(ci_slice_output: Path) -> None:
    catalogue = json.loads((ci_slice_output / "integrated_evidence_catalogue.json").read_text())
    anomaly_items = [
        i for i in catalogue if i["metric_name"] == "combined_operational_anomaly_flag"
    ]
    assert anomaly_items
    assert anomaly_items[0]["validity_status"] == "valid"
    assert anomaly_items[0]["statement_class"] == "MODEL-INFERRED"


def test_b_insufficient_fault_evidence_abstains() -> None:
    anchor = SliceAnchor(
        machine_id="MACH-X",
        plant_id="PLANT-01",
        line_id="LINE-01",
        observation_time="2026-01-03T02:00:00Z",
        sensor_event_id="FH-1",
        selection_reason="test",
    )
    alignment = build_alignment_report(
        anchor,
        kpi_record=None,
        reporting_window=None,
        failure_prediction_rows=[],
        telemetry_rows=[],
    )
    diagnosis = build_structured_diagnosis(
        run_id="IVS-test",
        alignment=alignment,
        catalogue=[],
        telemetry_rows=[],
    )
    assert diagnosis.payload["abstention_or_escalation_status"] == "abstain_insufficient_evidence"


def test_c_contradictory_evidence_counterevidence() -> None:
    item = EvidenceItem(
        evidence_id="e1",
        source_pipeline="industrial_anomaly",
        source_manifest_path="/m.json",
        source_run_id="run",
        source_artefact_path="/scores.jsonl",
        record_identifier="FH-1",
        asset_identity={"machine_id": "MACH-1"},
        event_time="2026-01-03T02:00:00Z",
        metric_name="combined_operational_anomaly_flag",
        metric_value=False,
        units=None,
        evidence_checksum=record_checksum({"flag": False}),
        capability_provenance="simulated_grounding_v1",
        validity_status="valid",
        statement_class="MODEL-INFERRED",
    )
    anchor = SliceAnchor("MACH-1", "P", "L", "2026-01-03T02:00:00Z", "FH-1", "test")
    alignment = build_alignment_report(
        anchor,
        kpi_record=None,
        reporting_window=None,
        failure_prediction_rows=[],
        telemetry_rows=[],
    )
    diagnosis = build_structured_diagnosis(
        run_id="IVS-test",
        alignment=alignment,
        catalogue=[item],
        telemetry_rows=[],
    )
    assert diagnosis.payload["counterevidence"]


def test_d_source_checksum_tampering(tmp_path: Path) -> None:
    upstream_root = tmp_path / "upstream"
    upstream = write_integration_upstream(upstream_root, populate_failure_risk=False)
    config_path = write_vertical_slice_test_config(
        tmp_path,
        upstream,
        profile_version="2026.12-upgrade-m11-ci-integration",
        populate_failure_risk=False,
    )
    cfg = load_vertical_slice_config(config_path)
    upstream = verify_upstream_sources(cfg)
    scores_path = Path(str(upstream.anomaly_artefacts["operational_anomaly_scores"]["path"]))
    original = scores_path.read_bytes()
    scores_path.write_bytes(original + b"tamper")
    with pytest.raises(DataContractError, match="Checksum mismatch"):
        verify_upstream_sources(cfg)
    scores_path.write_bytes(original)


def test_e_cross_machine_contamination_rejected() -> None:
    anchor = SliceAnchor("MACH-1", "P", "L", "2026-01-03T08:00:00Z", "FH-1", "test")
    alignment = build_alignment_report(
        anchor,
        kpi_record={"machine_id": "MACH-1", "oee": 0.1},
        reporting_window={"start_utc": "2026-01-01T00:00:00Z", "end_utc": "2026-02-01T00:00:00Z"},
        failure_prediction_rows=[
            {"machine_id": "MACH-OTHER", "observation_time": "2026-01-03T08:00:00Z"}
        ],
        telemetry_rows=[{"timestamp": "2026-01-03T08:00:00Z"}],
    )
    assert alignment.cross_machine_rejections


def test_f_invalid_timestamp_order_abstains() -> None:
    anchor = SliceAnchor("MACH-1", "P", "L", "2026-01-03T14:00:00Z", "FH-1", "test")
    alignment = build_alignment_report(
        anchor,
        kpi_record={"machine_id": "MACH-1"},
        reporting_window={"start_utc": "2026-01-01T00:00:00Z", "end_utc": "2026-02-01T00:00:00Z"},
        failure_prediction_rows=[
            {"machine_id": "MACH-1", "observation_time": "2026-01-03T02:00:00Z"}
        ],
        telemetry_rows=[{"timestamp": "2026-01-03T08:00:00Z"}],
    )
    assert alignment.timestamp_order_valid is False
    diagnosis = build_structured_diagnosis(
        run_id="IVS-test",
        alignment=alignment,
        catalogue=[],
        telemetry_rows=[],
    )
    assert diagnosis.payload["abstention_or_escalation_status"] == "abstain_invalid_timestamp_order"


def test_g_missing_operational_kpi() -> None:
    anchor = SliceAnchor("MACH-1", "P", "L", "2026-01-03T02:00:00Z", "FH-1", "test")
    alignment = build_alignment_report(
        anchor,
        kpi_record=None,
        reporting_window=None,
        failure_prediction_rows=[],
        telemetry_rows=[],
    )
    assert alignment.kpi_alignment == "missing"


def test_h_weak_failure_risk_missingness(ci_slice_output: Path) -> None:
    catalogue = json.loads((ci_slice_output / "integrated_evidence_catalogue.json").read_text())
    fr = [i for i in catalogue if i["metric_name"] == "failure_risk_probability"]
    assert fr
    assert fr[0]["validity_status"] in {"missing", "advisory_low_confidence"}


def test_i_denied_proposal_review(tmp_path: Path, ci_slice_output: Path) -> None:
    proposal_payload = json.loads((ci_slice_output / "maintenance_proposal.json").read_text())
    proposal = MaintenanceProposal(
        proposal_id=proposal_payload["proposal_id"],
        proposal_hash=proposal_payload["proposal_integrity_hash"],
        payload=proposal_payload,
    )
    ledger = tmp_path / "ledger.jsonl"
    record = append_review_decision(
        ledger,
        proposal=proposal,
        reviewer_id="engineer-1",
        decision="deny",
        reason="Insufficient production evidence",
    )
    assert record.payload["decision"] == "deny"


def test_j_edited_proposal(tmp_path: Path, ci_slice_output: Path) -> None:
    proposal_payload = json.loads((ci_slice_output / "maintenance_proposal.json").read_text())
    proposal = MaintenanceProposal(
        proposal_id=proposal_payload["proposal_id"],
        proposal_hash=proposal_payload["proposal_integrity_hash"],
        payload=proposal_payload,
    )
    ledger = tmp_path / "ledger.jsonl"
    edited = {"suggested_action_category": "inspect", "urgency": "low"}
    record = append_review_decision(
        ledger,
        proposal=proposal,
        reviewer_id="engineer-2",
        decision="edit",
        reason="Narrow scope",
        edited_proposal_content=edited,
    )
    assert record.payload["edited_proposal"] == edited


def test_k_duplicate_conflicting_approval(tmp_path: Path, ci_slice_output: Path) -> None:
    proposal_payload = json.loads((ci_slice_output / "maintenance_proposal.json").read_text())
    proposal = MaintenanceProposal(
        proposal_id=proposal_payload["proposal_id"],
        proposal_hash=proposal_payload["proposal_integrity_hash"],
        payload=proposal_payload,
    )
    ledger = tmp_path / "ledger.jsonl"
    append_review_decision(
        ledger,
        proposal=proposal,
        reviewer_id="engineer-3",
        decision="approve",
        reason="ok",
    )
    with pytest.raises(DataContractError, match="conflicting"):
        append_review_decision(
            ledger,
            proposal=proposal,
            reviewer_id="engineer-3",
            decision="deny",
            reason="changed mind",
        )


def test_l_no_reviewer_identity(tmp_path: Path, ci_slice_output: Path) -> None:
    proposal_payload = json.loads((ci_slice_output / "maintenance_proposal.json").read_text())
    proposal = MaintenanceProposal(
        proposal_id=proposal_payload["proposal_id"],
        proposal_hash=proposal_payload["proposal_integrity_hash"],
        payload=proposal_payload,
    )
    with pytest.raises(DataContractError, match="Reviewer identity"):
        append_review_decision(
            tmp_path / "ledger.jsonl",
            proposal=proposal,
            reviewer_id="  ",
            decision="approve",
            reason="x",
        )


def test_simulated_reviewer_label(tmp_path: Path, ci_slice_output: Path) -> None:
    proposal_payload = json.loads((ci_slice_output / "maintenance_proposal.json").read_text())
    proposal = MaintenanceProposal(
        proposal_id=proposal_payload["proposal_id"],
        proposal_hash=proposal_payload["proposal_integrity_hash"],
        payload=proposal_payload,
    )
    record = append_review_decision(
        tmp_path / "ledger.jsonl",
        proposal=proposal,
        reviewer_id="local-user",
        decision="approve",
        reason="ci simulation",
        simulated=True,
    )
    assert record.payload["simulated_reviewer"] is True
    assert record.payload["reviewer_id"] == SIMULATED_REVIEWER_ID


def test_deterministic_rerun_hash_stable(ci_slice_output: Path, tmp_path_factory) -> None:
    root = tmp_path_factory.mktemp("ivs_rerun_root")
    upstream = write_integration_upstream(root / "upstream", populate_failure_risk=False)
    config = write_vertical_slice_test_config(
        root,
        upstream,
        profile_version="2026.12-upgrade-m11-ci-integration",
        populate_failure_risk=False,
    )
    out_a = run_vertical_slice(config, output_directory=root / "a", overwrite=True).output_directory
    out_b = run_vertical_slice(config, output_directory=root / "b", overwrite=True).output_directory
    cat_a = (out_a / "integrated_evidence_catalogue.json").read_bytes()
    cat_b = (out_b / "integrated_evidence_catalogue.json").read_bytes()
    assert sha256_file(out_a / "integrated_evidence_catalogue.json") == sha256_file(
        out_b / "integrated_evidence_catalogue.json"
    )
    assert cat_a == cat_b


def test_reviewed_run_overwrite_rejected(ci_slice_output: Path) -> None:
    proposal_payload = json.loads((ci_slice_output / "maintenance_proposal.json").read_text())
    proposal = MaintenanceProposal(
        proposal_id=proposal_payload["proposal_id"],
        proposal_hash=proposal_payload["proposal_integrity_hash"],
        payload=proposal_payload,
    )
    ledger = ci_slice_output / "human_review_ledger.jsonl"
    append_review_decision(
        ledger,
        proposal=proposal,
        reviewer_id="engineer-guard",
        decision="approve",
        reason="ledger preservation regression",
        simulated=True,
    )
    config_path = ci_slice_output.parent / "industrial_vertical_slice.yaml"
    with pytest.raises(ConfigurationError, match="Refusing --overwrite"):
        run_vertical_slice(config_path, output_directory=ci_slice_output, overwrite=True)
    assert ledger.read_text(encoding="utf-8").strip()


def test_proposal_safety_constraints(ci_slice_output: Path) -> None:
    proposal = json.loads((ci_slice_output / "maintenance_proposal.json").read_text())
    diagnosis = json.loads((ci_slice_output / "structured_fault_diagnosis.json").read_text())
    built = build_maintenance_proposal(
        StructuredDiagnosis(diagnosis_id=diagnosis["diagnosis_id"], payload=diagnosis)
    )
    assert built.payload["urgency"] in {"low", "medium"}
    assert proposal["allowed_dispositions_when_incomplete"]
