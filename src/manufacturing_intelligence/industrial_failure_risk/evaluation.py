"""Held-out failure-risk evaluation metrics."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]
from sklearn.metrics import (  # type: ignore[import-untyped]
    average_precision_score,
    confusion_matrix,
    roc_auc_score,
)

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.industrial_failure_risk.calibration import (
    brier_score,
    expected_calibration_error,
    reliability_bins,
)
from manufacturing_intelligence.industrial_failure_risk.definitions import (
    MIN_EVAL_NEGATIVES,
    MIN_EVAL_POSITIVES,
    MIN_INDEPENDENT_ASSETS_EVAL,
)
from manufacturing_intelligence.industrial_failure_risk.labels import (
    ExclusionReason,
    ProspectiveLabel,
)


def build_evaluation_frame(
    features: pd.DataFrame,
    labels: pd.DataFrame,
) -> pd.DataFrame:
    label_cols = [
        "sensor_event_id",
        "observation_time",
        "prediction_time",
        "failure_observed_by_prediction_time",
        "recovery_indicator",
        "machine_id",
    ]
    available = [column for column in label_cols if column in labels.columns]
    label_frame = labels.loc[:, available].copy()
    overlap = set(features.columns).intersection(set(label_frame.columns)) - {"sensor_event_id"}
    label_frame = label_frame.drop(columns=list(overlap), errors="ignore")
    merged = features.merge(label_frame, on="sensor_event_id", how="left")
    if "machine_id" not in merged.columns:
        raise DataContractError("Evaluation frame missing machine_id after label join")
    return merged


def eligible_eval_rows(
    frame: pd.DataFrame,
    *,
    evaluation_cutoff: pd.Timestamp,
) -> pd.DataFrame:
    observation = pd.to_datetime(frame["observation_time"], utc=True)
    maturity = pd.to_datetime(frame["horizon_outcome_maturity_time"], utc=True, errors="coerce")
    mask = (
        (frame["prospective_exclusion_reason"] == ExclusionReason.INCLUDED.value)
        & (
            frame["prospective_label"].isin(
                [ProspectiveLabel.POSITIVE.value, ProspectiveLabel.NEGATIVE.value]
            )
        )
        & maturity.notna()
        & (maturity <= evaluation_cutoff)
        & (observation <= evaluation_cutoff)
        & (~frame["feature_warmup_flag"].astype(bool))
    )
    return frame.loc[mask].copy()


def evaluate_binary_predictions(
    frame: pd.DataFrame,
    probabilities: np.ndarray,
    *,
    model_name: str,
    decision_threshold: float,
) -> dict[str, Any]:
    if frame.empty:
        return {
            "model_name": model_name,
            "status": "suppressed",
            "reason": "no_matured_evaluation_rows",
            "evaluation_row_count": 0,
            "limitations": [
                {
                    "code": "no_matured_outcomes",
                    "message": "No eligible held-out rows with matured horizon labels.",
                }
            ],
        }
    y_true = (frame["prospective_label"] == ProspectiveLabel.POSITIVE.value).astype(int).to_numpy()
    y_prob = np.asarray(probabilities, dtype=float)
    y_pred = (y_prob >= decision_threshold).astype(int)
    positives = int(np.sum(y_true))
    negatives = int(len(y_true) - positives)
    assets = int(frame["machine_id"].astype(str).nunique())
    limitations: list[dict[str, str]] = []
    status = "available"
    reason = None
    if positives < MIN_EVAL_POSITIVES or negatives < MIN_EVAL_NEGATIVES:
        status = "suppressed"
        reason = "insufficient_class_support_in_evaluation"
    if assets < MIN_INDEPENDENT_ASSETS_EVAL:
        limitations.append(
            {
                "code": "low_independent_asset_count",
                "message": (
                    f"Only {assets} machines in evaluation slice; asset-level evidence limited."
                ),
            }
        )
    metrics = _core_metrics(y_true, y_pred, y_prob, status=status)
    metrics.update(
        {
            "model_name": model_name,
            "status": status,
            "reason": reason,
            "evaluation_row_count": len(frame),
            "evaluation_positive_count": positives,
            "evaluation_negative_count": negatives,
            "independent_asset_count": assets,
            "decision_threshold": decision_threshold,
            "alert_count": int(np.sum(y_pred)),
            "alert_rate": float(np.mean(y_pred)) if len(y_pred) else None,
            "brier_score": brier_score(y_true, y_prob) if status == "available" else None,
            "expected_calibration_error": expected_calibration_error(y_true, y_prob)
            if status == "available"
            else None,
            "reliability_bins": reliability_bins(y_true, y_prob) if status == "available" else None,
            "limitations": limitations,
        }
    )
    return metrics


def compute_lead_times(
    frame: pd.DataFrame,
    probabilities: np.ndarray,
    *,
    decision_threshold: float,
    machine_context: pd.DataFrame,
) -> dict[str, Any]:
    context = machine_context.set_index("machine_id")
    working = frame.copy()
    working["predicted_positive"] = probabilities >= decision_threshold
    working["observation_time"] = pd.to_datetime(working["observation_time"], utc=True)
    leads: list[float] = []
    for machine_id, group in working.groupby("machine_id"):
        if machine_id not in context.index:
            continue
        failure_time = context.loc[machine_id, "machine_failure_time"]
        if not isinstance(failure_time, pd.Timestamp):
            continue
        positives = group[group["predicted_positive"] & (group["observation_time"] < failure_time)]
        if positives.empty:
            continue
        first_alert = positives["observation_time"].min()
        hours = (failure_time - first_alert).total_seconds() / 3600.0
        leads.append(float(hours))
    if not leads:
        return {
            "status": "suppressed",
            "reason": "no_matched_failure_alerts",
            "lead_time_hours_median": None,
            "detected_failure_count": 0,
        }
    return {
        "status": "available",
        "reason": None,
        "lead_time_hours_median": float(np.median(leads)),
        "lead_time_hours_mean": float(np.mean(leads)),
        "detected_failure_count": len(leads),
    }


def comparison_table(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in entries:
        rows.append(
            {
                "model": item.get("model_name"),
                "status": item.get("status"),
                "pr_auc": item.get("average_precision"),
                "roc_auc": item.get("roc_auc"),
                "f1": item.get("f1"),
                "precision": item.get("precision"),
                "recall": item.get("recall"),
                "alert_rate": item.get("alert_rate"),
                "brier_score": item.get("brier_score"),
                "ece": item.get("expected_calibration_error"),
                "lead_time_median_hours": item.get("lead_time_hours_median"),
                "evaluation_row_count": item.get("evaluation_row_count"),
                "independent_asset_count": item.get("independent_asset_count"),
                "limitations": item.get("limitations"),
            }
        )
    return rows


def outperform_claim(table: list[dict[str, Any]]) -> dict[str, Any]:
    available = [row for row in table if row.get("status") == "available"]
    if len(available) < 2:
        return {"status": "no_claim", "reason": "insufficient_comparable_models"}
    by_pr = sorted(
        available,
        key=lambda row: (row.get("pr_auc") is not None, row.get("pr_auc") or -1.0),
        reverse=True,
    )
    best = by_pr[0]
    heuristic = next(
        (row for row in available if row.get("model") == "heuristic_point_in_time"), None
    )
    learned = next(
        (
            row
            for row in available
            if str(row.get("model", "")).startswith("logistic")
            or str(row.get("model", "")).startswith("random")
        ),
        None,
    )
    if heuristic is None or learned is None:
        return {"status": "no_claim", "reason": "missing_baseline_or_learned_model"}
    if learned.get("pr_auc") is None or heuristic.get("pr_auc") is None:
        return {"status": "no_claim", "reason": "missing_pr_auc"}
    outperforms = float(learned["pr_auc"]) > float(heuristic["pr_auc"])
    return {
        "status": "available" if outperforms else "no_claim",
        "reason": None if outperforms else "learned_model_not_better_than_heuristic",
        "best_model": best.get("model"),
        "learned_pr_auc": learned.get("pr_auc"),
        "heuristic_pr_auc": heuristic.get("pr_auc"),
    }


def _core_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: np.ndarray,
    *,
    status: str,
) -> dict[str, Any]:
    positives = int(np.sum(y_true))
    negatives = int(len(y_true) - positives)
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = 2 * precision * recall / (precision + recall)
    else:
        f1 = None
    fpr = fp / negatives if negatives else None
    fnr = fn / positives if positives else None
    pr_auc = None
    roc = None
    if status == "available" and positives > 0 and negatives > 0:
        pr_auc = float(average_precision_score(y_true, y_prob))
        roc = float(roc_auc_score(y_true, y_prob))
    matrix = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_positive_rate": fpr,
        "false_negative_rate": fnr,
        "confusion_matrix": matrix,
        "average_precision": pr_auc,
        "roc_auc": roc,
        "true_positives": tp,
        "false_positives": fp,
        "true_negatives": tn,
        "false_negatives": fn,
    }
