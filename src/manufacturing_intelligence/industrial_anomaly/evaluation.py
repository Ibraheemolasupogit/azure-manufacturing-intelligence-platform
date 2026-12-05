"""Bounded anomaly evaluation against M04 labels."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.common.exceptions import DataContractError


@dataclass(frozen=True)
class EvaluationUnit:
    """How predictions align to ground truth."""

    join_key: str
    ground_truth_field: str
    time_field: str
    label_available_field: str
    description: str

    def to_dict(self) -> dict[str, str]:
        return {
            "join_key": self.join_key,
            "ground_truth_field": self.ground_truth_field,
            "time_field": self.time_field,
            "label_available_field": self.label_available_field,
            "description": self.description,
        }


DEFAULT_EVALUATION_UNIT = EvaluationUnit(
    join_key="sensor_event_id",
    ground_truth_field="is_anomalous",
    time_field="observation_time",
    label_available_field="label_available_time",
    description=(
        "Point-level anomaly detection at observation_time vs is_anomalous. "
        "Maturity uses anomaly_label_matured (M05A): regime labels are contemporaneous; "
        "window-censored negatives mature at observation_window_end. "
        "M04 label_available_time applies to survival/TTF fields only."
    ),
)

COMBINED_DECISION_RULE = (
    "combined_operational_flag = "
    "robust_zscore_anomaly_flag OR isolation_forest_anomaly_flag "
    "(operational baselines only; batch_diagnostic_if_flag excluded)."
)


def join_evaluation_frame(
    scores: pd.DataFrame,
    labels: pd.DataFrame,
    features: pd.DataFrame,
    *,
    unit: EvaluationUnit = DEFAULT_EVALUATION_UNIT,
) -> pd.DataFrame:
    """Join scores to labels without pulling label fields into feature columns."""
    label_cols = [
        unit.join_key,
        unit.ground_truth_field,
        unit.label_available_field,
        "fault_category",
        "machine_id",
        "right_censored",
    ]
    available = [column for column in label_cols if column in labels.columns]
    label_frame = labels.loc[:, available].copy()
    label_frame[unit.label_available_field] = pd.to_datetime(
        label_frame[unit.label_available_field], utc=True
    )
    merged = features[[unit.join_key, unit.time_field, "feature_warmup_flag", "machine_id"]].merge(
        scores,
        on=unit.join_key,
        how="inner",
    )
    merged = merged.merge(label_frame, on=unit.join_key, how="left", suffixes=("", "_label"))
    merged[unit.time_field] = pd.to_datetime(merged[unit.time_field], utc=True)
    return merged


def binary_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    """Compute precision, recall, F1, and FPR with explicit class support."""
    positives = int(np.sum(y_true))
    negatives = int(len(y_true) - positives)
    predicted_positive = int(np.sum(y_pred))
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    precision = tp / predicted_positive if predicted_positive else None
    recall = tp / positives if positives else None
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = 2 * precision * recall / (precision + recall)
    else:
        f1 = None
    fpr = fp / negatives if negatives else None
    return {
        "support_positive": positives,
        "support_negative": negatives,
        "support_predicted_positive": predicted_positive,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "true_negatives": int(np.sum((y_true == 0) & (y_pred == 0))),
        "confusion_matrix": {
            "tn": int(np.sum((y_true == 0) & (y_pred == 0))),
            "fp": fp,
            "fn": fn,
            "tp": tp,
        },
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_positive_rate": fpr,
        "pr_auc": None,
        "class_support_sufficient": positives > 0 and negatives > 0,
    }


def evaluate_scores(
    frame: pd.DataFrame,
    *,
    unit: EvaluationUnit = DEFAULT_EVALUATION_UNIT,
    exclude_warmup: bool = True,
    score_columns: tuple[tuple[str, str], ...] = (
        ("robust_zscore_anomaly_flag", "robust_zscore"),
        ("isolation_forest_anomaly_flag", "isolation_forest"),
        ("combined_operational_flag", "combined_operational"),
    ),
) -> dict[str, Any]:
    """Aggregate metrics overall and by scenario/asset."""
    if "anomaly_label_matured" not in frame.columns:
        raise DataContractError(
            "Frame must include anomaly_label_matured from label_maturity policy"
        )
    eligible = frame[frame["anomaly_label_matured"]].copy()
    if exclude_warmup:
        eligible = eligible[~eligible["feature_warmup_flag"]]
    if eligible.empty:
        raise DataContractError(
            "No eligible evaluation rows after warmup and anomaly label maturity"
        )
    y_true = eligible[unit.ground_truth_field].astype(bool).astype(int).to_numpy()
    overall: dict[str, Any] = {
        "evaluation_unit": unit.to_dict(),
        "combined_decision_rule": COMBINED_DECISION_RULE,
        "rows_evaluated": len(eligible),
        "warmup_excluded": exclude_warmup,
        "models": {},
        "synthetic_data_limitation": (
            "Metrics are on deterministic M04 synthetic scenarios only; "
            "not indicative of production performance."
        ),
    }
    score_value_columns = {
        "robust_zscore": "robust_zscore_abs",
        "isolation_forest": "isolation_forest_score",
        "combined_operational": "robust_zscore_abs",
    }
    for flag_col, model_name in score_columns:
        if flag_col not in eligible.columns:
            continue
        y_pred = eligible[flag_col].astype(bool).astype(int).to_numpy()
        model_metrics = binary_metrics(y_true, y_pred)
        value_col = score_value_columns.get(model_name)
        if value_col and value_col in eligible.columns:
            model_metrics["pr_auc"] = _pr_auc(y_true, eligible[value_col].astype(float).to_numpy())
        model_metrics["per_fault_category"] = _group_metrics(
            eligible, unit.ground_truth_field, flag_col, "fault_category"
        )
        model_metrics["per_asset"] = _group_metrics(
            eligible, unit.ground_truth_field, flag_col, "machine_id"
        )
        model_metrics["detection_delay_summary"] = _detection_delay(
            eligible, unit.ground_truth_field, flag_col
        )
        overall["models"][model_name] = model_metrics
    return overall


def _group_metrics(
    frame: pd.DataFrame,
    truth_col: str,
    pred_col: str,
    group_col: str,
) -> dict[str, Any]:
    if group_col not in frame.columns:
        return {}
    grouped: dict[str, Any] = {}
    for key, group in frame.groupby(group_col, sort=True):
        y_true = group[truth_col].astype(bool).astype(int).to_numpy()
        y_pred = group[pred_col].astype(bool).astype(int).to_numpy()
        metrics = binary_metrics(y_true, y_pred)
        if metrics["class_support_sufficient"]:
            grouped[str(key)] = metrics
        else:
            grouped[str(key)] = {
                "class_support_sufficient": False,
                "support_positive": metrics["support_positive"],
                "support_negative": metrics["support_negative"],
            }
    return grouped


def _detection_delay(
    frame: pd.DataFrame,
    truth_col: str,
    pred_col: str,
) -> dict[str, Any]:
    """Median minutes from first anomalous truth to first predicted flag per asset."""
    if "observation_time" not in frame.columns or "machine_id" not in frame.columns:
        return {}
    delays: list[float] = []
    for _machine, group in frame.groupby("machine_id", sort=True):
        ordered = group.sort_values("observation_time")
        truth_idx = ordered.index[ordered[truth_col].astype(bool)]
        if truth_idx.empty:
            continue
        first_truth_time = ordered.loc[truth_idx[0], "observation_time"]
        preds = ordered[
            ordered[pred_col].astype(bool) & (ordered["observation_time"] >= first_truth_time)
        ]
        if preds.empty:
            continue
        delay = (preds.iloc[0]["observation_time"] - first_truth_time).total_seconds() / 60.0
        delays.append(float(delay))
    if not delays:
        return {"median_delay_minutes": None, "sample_count": 0}
    return {
        "median_delay_minutes": float(np.median(delays)),
        "sample_count": len(delays),
    }


def _pr_auc(y_true: np.ndarray, y_score: np.ndarray) -> float | None:
    positives = int(np.sum(y_true))
    if positives == 0 or positives == len(y_true):
        return None
    order = np.argsort(-y_score)
    y_sorted = y_true[order]
    tp = np.cumsum(y_sorted)
    fp = np.cumsum(1 - y_sorted)
    precision = tp / np.maximum(tp + fp, 1)
    recall = tp / positives
    return float(np.trapezoid(precision, recall))
