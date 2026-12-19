"""Release 1 industrial vertical slice pipeline."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.common.exceptions import ConfigurationError, DataContractError
from manufacturing_intelligence.industrial_vertical_slice.alignment import (
    build_alignment_report,
    select_deterministic_anchor,
)
from manufacturing_intelligence.industrial_vertical_slice.catalogue import (
    build_evidence_catalogue,
    load_machine_kpi,
    machine_ids_in_kpi_artefact,
    telemetry_rows_for_anchor,
)
from manufacturing_intelligence.industrial_vertical_slice.config import (
    load_vertical_slice_config,
)
from manufacturing_intelligence.industrial_vertical_slice.diagnosis import (
    build_structured_diagnosis,
)
from manufacturing_intelligence.industrial_vertical_slice.human_review import (
    ledger_has_review_decisions,
)
from manufacturing_intelligence.industrial_vertical_slice.manifest import write_manifest
from manufacturing_intelligence.industrial_vertical_slice.proposal import build_maintenance_proposal
from manufacturing_intelligence.industrial_vertical_slice.reporting import (
    write_demonstration_report,
)
from manufacturing_intelligence.industrial_vertical_slice.run_identity import vertical_slice_run_id
from manufacturing_intelligence.industrial_vertical_slice.upstream import verify_upstream_sources


@dataclass(frozen=True)
class VerticalSliceResult:
    run_id: str
    output_directory: Path


def run_vertical_slice(
    config_path: Path | None,
    *,
    output_directory: Path | None = None,
    overwrite: bool | None = None,
) -> VerticalSliceResult:
    config = load_vertical_slice_config(config_path)
    out_dir = output_directory or config.output_directory
    should_overwrite = config.overwrite if overwrite is None else overwrite
    ledger_path = out_dir / "human_review_ledger.jsonl"
    if out_dir.exists() and any(out_dir.iterdir()) and not should_overwrite:
        raise ConfigurationError(
            f"Output directory {out_dir} is not empty; pass --overwrite to replace run"
        )
    if should_overwrite and ledger_has_review_decisions(ledger_path):
        raise ConfigurationError(
            f"Refusing --overwrite for {out_dir}: human_review_ledger.jsonl contains review "
            "decisions. Use a fresh --output-directory to rerun without deleting approval history."
        )
    out_dir.mkdir(parents=True, exist_ok=True)

    upstream = verify_upstream_sources(config)
    scores_meta = upstream.anomaly_artefacts["operational_anomaly_scores"]
    anomaly_scores_path = Path(str(scores_meta["path"]))

    kpi_path = Path(str(upstream.kpi_artefacts["machine_kpi_records"]["path"]))
    kpi_machine_ids: set[str] | None = None
    if config.prefer_kpi_coverage_for_anchor:
        kpi_machine_ids = machine_ids_in_kpi_artefact(kpi_path)

    anchor = select_deterministic_anchor(
        upstream,
        config.upstream.telemetry_path,
        anomaly_scores_path,
        upstream.anomaly_manifest_path,
        prefer_kpi_machine_ids=kpi_machine_ids,
    )
    telemetry_rows = telemetry_rows_for_anchor(config.upstream.telemetry_path, anchor)

    window = config.reporting_window
    kpi_record = load_machine_kpi(kpi_path, anchor.machine_id, window.window_id)
    reporting_window = {
        "window_id": window.window_id,
        "start_utc": window.start_utc,
        "end_utc": window.end_utc,
    }

    predictions_path = Path(
        str(upstream.failure_risk_artefacts["failure_risk_predictions"]["path"])
    )
    failure_predictions: list[dict[str, Any]] = []
    if predictions_path.is_file() and predictions_path.stat().st_size > 0:
        all_prediction_rows = pd.read_json(predictions_path, lines=True).to_dict(orient="records")
        failure_predictions = [
            row for row in all_prediction_rows if str(row.get("machine_id")) == anchor.machine_id
        ]

    failure_manifest = json.loads(upstream.failure_risk_manifest_path.read_text(encoding="utf-8"))
    analytical = failure_manifest.get("analytical_evidence", failure_manifest)
    attrition_path = Path(
        str(analytical.get("artefacts", {}).get("cohort_attrition", {}).get("path", ""))
    )
    eval_summary: dict[str, Any] = {}
    if attrition_path.is_file():
        eval_summary = json.loads(attrition_path.read_text(encoding="utf-8"))

    alignment = build_alignment_report(
        anchor,
        kpi_record=kpi_record,
        reporting_window=reporting_window,
        failure_prediction_rows=failure_predictions,
        telemetry_rows=telemetry_rows,
    )
    if alignment.cross_machine_rejections:
        raise DataContractError(
            "Cross-machine evidence contamination detected: "
            + ", ".join(alignment.cross_machine_rejections)
        )

    catalogue = build_evidence_catalogue(
        upstream,
        anchor,
        kpi_record=kpi_record,
        reporting_window_id=window.window_id,
        failure_predictions=failure_predictions,
        failure_risk_eval_summary=eval_summary,
    )

    run_id = vertical_slice_run_id(config, upstream.fingerprints)
    diagnosis = build_structured_diagnosis(
        run_id=run_id,
        alignment=alignment,
        catalogue=catalogue,
        telemetry_rows=telemetry_rows,
        profile_version=config.profile_version,
    )
    proposal = build_maintenance_proposal(diagnosis)

    catalogue_path = out_dir / "integrated_evidence_catalogue.json"
    diagnosis_path = out_dir / "structured_fault_diagnosis.json"
    proposal_path = out_dir / "maintenance_proposal.json"
    alignment_path = out_dir / "alignment_report.json"
    catalogue_path.write_text(
        json.dumps([item.to_dict() for item in catalogue], indent=2, sort_keys=True),
        encoding="utf-8",
    )
    diagnosis_path.write_text(
        json.dumps(diagnosis.to_dict(), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    proposal_path.write_text(
        json.dumps(proposal.to_dict(), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    alignment_path.write_text(
        json.dumps(
            {
                "anchor": alignment.anchor.__dict__,
                "kpi_alignment": alignment.kpi_alignment,
                "kpi_notes": alignment.kpi_notes,
                "failure_risk_alignment": alignment.failure_risk_alignment,
                "failure_risk_notes": alignment.failure_risk_notes,
                "timestamp_order_valid": alignment.timestamp_order_valid,
                "cross_machine_rejections": alignment.cross_machine_rejections,
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    if should_overwrite or not ledger_path.is_file():
        ledger_path.write_text("", encoding="utf-8")

    lineage = {
        "fault_generation_manifest": str(upstream.fault_manifest_path),
        "fault_generation_run_id": upstream.fault_generation_run_id,
        "telemetry_path": str(upstream.telemetry_path),
        "anomaly_manifest": str(upstream.anomaly_manifest_path),
        "anomaly_run_id": upstream.anomaly_run_id,
        "manufacturing_kpi_manifest": str(upstream.kpi_manifest_path),
        "manufacturing_kpi_run_id": upstream.kpi_run_id,
        "failure_risk_manifest": str(upstream.failure_risk_manifest_path),
        "failure_risk_run_id": upstream.failure_risk_run_id,
    }

    report_path = out_dir / "vertical_slice_demonstration_report.md"
    artefact_paths: dict[str, Path] = {
        "integrated_evidence_catalogue": catalogue_path,
        "structured_fault_diagnosis": diagnosis_path,
        "maintenance_proposal": proposal_path,
        "alignment_report": alignment_path,
        "human_review_ledger": ledger_path,
    }
    if config.write_markdown_report:
        write_demonstration_report(
            report_path,
            run_id=run_id,
            lineage=lineage,
            alignment=json.loads(alignment_path.read_text(encoding="utf-8")),
            diagnosis=diagnosis.to_dict(),
            proposal=proposal.to_dict(),
        )
        artefact_paths["vertical_slice_demonstration_report"] = report_path

    runtime_metadata = {"executed_at_utc": datetime.now(tz=UTC).isoformat()}
    write_manifest(
        config,
        run_id=run_id,
        upstream_fingerprints=upstream.fingerprints,
        lineage=lineage,
        artefact_paths=artefact_paths,
        output_directory=out_dir,
        runtime_metadata=runtime_metadata,
    )

    return VerticalSliceResult(run_id=run_id, output_directory=out_dir)
