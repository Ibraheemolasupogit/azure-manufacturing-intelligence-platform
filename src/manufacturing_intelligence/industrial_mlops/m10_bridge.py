"""Bridge M10 failure-risk evaluation artefacts into M13 lifecycle without retraining."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_mlops.experiment_tracking import environment_identity


def load_m10_failure_risk_evidence(run_directory: Path) -> dict[str, Any]:
    manifest_path = run_directory / "failure_risk_manifest.json"
    eval_path = run_directory / "reports" / "failure_risk_evaluation.json"
    comparison_path = run_directory / "reports" / "model_comparison.json"
    attrition_path = run_directory / "reports" / "cohort_attrition.json"
    if not manifest_path.is_file():
        raise DataContractError(f"M10 manifest missing: {manifest_path}")
    if not eval_path.is_file():
        raise DataContractError(f"M10 evaluation report missing: {eval_path}")
    if not comparison_path.is_file():
        raise DataContractError(f"M10 model comparison missing: {comparison_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    evaluation = json.loads(eval_path.read_text(encoding="utf-8"))
    comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
    attrition = (
        json.loads(attrition_path.read_text(encoding="utf-8")) if attrition_path.is_file() else {}
    )
    analytical = manifest.get("analytical_evidence", manifest)
    return {
        "run_id": analytical.get("run_id"),
        "manifest_sha256": sha256_file(manifest_path),
        "evaluation_sha256": sha256_file(eval_path),
        "chronological_partition": analytical.get("chronological_partition"),
        "evaluation_summary": analytical.get("evaluation_summary"),
        "input_hashes": analytical.get("input_hashes"),
        "failure_risk_framework_version": analytical.get("failure_risk_framework_version"),
        "evaluation_report": evaluation,
        "model_comparison": comparison,
        "cohort_attrition": attrition,
        "environment_identity": environment_identity(),
    }


def m10_model_metrics_for_promotion(
    evidence: dict[str, Any],
    *,
    model_name: str = "logistic_regression",
) -> dict[str, Any]:
    comparison_doc = evidence.get("model_comparison", {})
    comparisons = comparison_doc.get("models", [])
    held_out = evidence.get("evaluation_report", {}).get("held_out", [])
    held_row = _find_model_row(held_out, model_name, key="model_name")
    row = _find_model_row(comparisons, model_name) or held_row
    if row is None:
        return {
            "status": "suppressed",
            "reason_code": "m10_model_row_missing",
            "model_name": model_name,
        }
    summary = evidence.get("evaluation_summary") or {}
    attrition = evidence.get("cohort_attrition") or {}
    eval_eligible = int(
        summary.get("rows_evaluated")
        or attrition.get("evaluation_eligible_rows")
        or row.get("evaluation_row_count")
        or 0
    )
    eval_pos = 0
    if held_row is not None:
        eval_pos = int(held_row.get("evaluation_positive_count", 0))
    elif row is not None:
        eval_pos = int(row.get("evaluation_positive_count", 0))
    status = str(row.get("status", "available"))
    return {
        "status": status if status != "suppressed" else "suppressed",
        "reason_code": row.get("reason"),
        "model_name": model_name,
        "pr_auc": row.get("pr_auc"),
        "roc_auc": row.get("roc_auc"),
        "recall": row.get("recall"),
        "precision": row.get("precision"),
        "f1": row.get("f1"),
        "brier": row.get("brier_score", row.get("brier")),
        "ece": row.get("expected_calibration_error", row.get("ece")),
        "alert_rate": row.get("alert_rate"),
        "mature_evaluation_rows": eval_eligible,
        "evaluation_positives": eval_pos,
        "source": "m10_existing_evaluation",
    }


def write_m10_registration_stub(
    path: Path,
    *,
    evidence: dict[str, Any],
    model_version: str,
) -> None:
    """Register M10 candidate metadata; artefact remains external JSON stub pointer."""
    payload = {
        "model_version": model_version,
        "source_run_id": evidence.get("run_id"),
        "manifest_sha256": evidence.get("manifest_sha256"),
        "evaluation_sha256": evidence.get("evaluation_sha256"),
        "note": (
            "M10 pipeline does not export sklearn bundles; M13 registers evaluation evidence "
            "and uses a placeholder artefact for registry integrity demos only"
        ),
        "promotion_metrics": m10_model_metrics_for_promotion(evidence),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _find_model_row(
    rows: object,
    model_name: str,
    *,
    key: str = "model",
) -> dict[str, Any] | None:
    if not isinstance(rows, list):
        return None
    for item in rows:
        if not isinstance(item, dict):
            continue
        name = str(item.get(key, item.get("model", item.get("model_name", ""))))
        if name == model_name or name.startswith(model_name):
            return item
    return None
