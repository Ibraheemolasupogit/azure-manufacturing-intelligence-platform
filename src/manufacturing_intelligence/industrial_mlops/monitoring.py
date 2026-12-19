"""Local model and data monitoring — drift vs performance degradation separated."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.industrial_mlops.definitions import (
    MIN_MONITORING_SAMPLES,
    PSI_ALERT_THRESHOLD,
    PSI_NUM_BINS,
)
from manufacturing_intelligence.industrial_mlops.model_artefact import LinearScoringModel


@dataclass(frozen=True)
class MonitoringReport:
    sample_count: int
    schema_violations: int
    missing_feature_rate: float
    feature_drift: dict[str, Any]
    prediction_drift: dict[str, Any]
    data_freshness_hours: float | None
    inference_error_count: int
    performance_when_labeled: dict[str, Any]
    drift_alerts: list[str]
    limitations: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_count": self.sample_count,
            "schema_violations": self.schema_violations,
            "missing_feature_rate": self.missing_feature_rate,
            "feature_drift": self.feature_drift,
            "prediction_drift": self.prediction_drift,
            "data_freshness_hours": self.data_freshness_hours,
            "inference_error_count": self.inference_error_count,
            "performance_when_labeled": self.performance_when_labeled,
            "drift_alerts": self.drift_alerts,
            "limitations": self.limitations,
            "recorded_at_utc": datetime.now(tz=UTC).isoformat(),
            "assumption_note": (
                "Population Stability Index on binned marginals; distribution drift is not "
                "confirmed model degradation without mature labels"
            ),
        }


def load_monitoring_batch(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise DataContractError(f"Monitoring batch missing: {path}")
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        records.append(json.loads(line))
    return records


def run_monitoring(
    *,
    reference_batch: list[dict[str, Any]],
    current_batch: list[dict[str, Any]],
    model: LinearScoringModel | None,
    expected_feature_names: tuple[str, ...],
    reference_freshness_hours: float | None,
) -> MonitoringReport:
    if len(current_batch) < MIN_MONITORING_SAMPLES:
        raise DataContractError(
            f"Insufficient monitoring samples (need >={MIN_MONITORING_SAMPLES})"
        )
    schema_violations = 0
    missing_slots = 0
    total_slots = 0
    ref_matrix: dict[str, list[float]] = {name: [] for name in expected_feature_names}
    cur_matrix: dict[str, list[float]] = {name: [] for name in expected_feature_names}
    ref_scores: list[float] = []
    cur_scores: list[float] = []
    inference_errors = 0
    labeled_pairs: list[tuple[float, int]] = []

    for row in reference_batch:
        feats, violation, missing = _extract_features(row, expected_feature_names)
        schema_violations += violation
        missing_slots += missing
        total_slots += len(expected_feature_names)
        for name, value in feats.items():
            ref_matrix[name].append(value)
        if model is not None:
            try:
                ref_scores.append(model.predict_proba(feats))
            except DataContractError:
                inference_errors += 1

    for row in current_batch:
        feats, violation, missing = _extract_features(row, expected_feature_names)
        schema_violations += violation
        missing_slots += missing
        total_slots += len(expected_feature_names)
        for name, value in feats.items():
            cur_matrix[name].append(value)
        label = row.get("mature_label")
        if model is not None:
            try:
                score = model.predict_proba(feats)
                cur_scores.append(score)
                if label is not None:
                    labeled_pairs.append((score, int(label)))
            except DataContractError:
                inference_errors += 1

    feature_drift = {
        name: _psi(ref_matrix[name], cur_matrix[name], bins=PSI_NUM_BINS)
        for name in expected_feature_names
    }
    prediction_drift = (
        _psi(ref_scores, cur_scores, bins=PSI_NUM_BINS)
        if model
        else {
            "status": "skipped",
            "reason": "no_model",
        }
    )
    drift_alerts: list[str] = []
    for name, stats in feature_drift.items():
        if stats.get("status") == "available" and float(stats.get("psi", 0)) >= PSI_ALERT_THRESHOLD:
            drift_alerts.append(f"feature_drift:{name}")
    if (
        isinstance(prediction_drift, dict)
        and prediction_drift.get("status") == "available"
        and float(prediction_drift.get("psi", 0)) >= PSI_ALERT_THRESHOLD
    ):
        drift_alerts.append("prediction_drift")

    performance = _labeled_performance(labeled_pairs)
    missing_rate = missing_slots / total_slots if total_slots else 0.0

    return MonitoringReport(
        sample_count=len(current_batch),
        schema_violations=schema_violations,
        missing_feature_rate=missing_rate,
        feature_drift=feature_drift,
        prediction_drift=prediction_drift,
        data_freshness_hours=reference_freshness_hours,
        inference_error_count=inference_errors,
        performance_when_labeled=performance,
        drift_alerts=drift_alerts,
        limitations=[
            "PSI assumes sufficient reference/current samples and stable bin edges",
            "Drift alerts require follow-up with mature-label performance checks",
        ],
    )


def write_monitoring_report(path: Path, report: MonitoringReport) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report.to_dict(), indent=2, sort_keys=True), encoding="utf-8")


def _extract_features(
    row: dict[str, Any],
    expected: tuple[str, ...],
) -> tuple[dict[str, float], int, int]:
    violations = 0
    missing = 0
    features = row.get("features", row)
    if not isinstance(features, dict):
        violations += 1
        features = {}
    extracted: dict[str, float] = {}
    for name in expected:
        if name not in features:
            missing += 1
            continue
        value = features[name]
        if not isinstance(value, (int, float)) or math.isnan(float(value)):
            violations += 1
            continue
        extracted[name] = float(value)
    extra_keys = set(features) - set(expected)
    if extra_keys and row.get("features") is not None:
        violations += len(extra_keys)
    return extracted, violations, missing


def _psi(reference: list[float], current: list[float], *, bins: int) -> dict[str, Any]:
    if len(reference) < MIN_MONITORING_SAMPLES or len(current) < MIN_MONITORING_SAMPLES:
        return {"status": "suppressed", "reason": "insufficient_samples"}
    ref = np.asarray(reference, dtype=float)
    cur = np.asarray(current, dtype=float)
    edges = np.quantile(ref, np.linspace(0, 1, bins + 1))
    edges = np.unique(edges)
    if len(edges) < 3:
        return {"status": "suppressed", "reason": "degenerate_bins"}
    ref_hist, _ = np.histogram(ref, bins=edges)
    cur_hist, _ = np.histogram(cur, bins=edges)
    ref_pct = ref_hist / max(ref_hist.sum(), 1)
    cur_pct = cur_hist / max(cur_hist.sum(), 1)
    psi = 0.0
    for r, c in zip(ref_pct, cur_pct, strict=True):
        r_safe = max(float(r), 1e-6)
        c_safe = max(float(c), 1e-6)
        psi += (c_safe - r_safe) * math.log(c_safe / r_safe)
    return {
        "status": "available",
        "psi": psi,
        "bins": len(edges) - 1,
        "threshold": PSI_ALERT_THRESHOLD,
    }


def _labeled_performance(pairs: list[tuple[float, int]]) -> dict[str, Any]:
    if not pairs:
        return {"status": "suppressed", "reason": "no_mature_labels"}
    scores, labels = zip(*pairs, strict=True)
    positives = sum(labels)
    if positives < 1 or positives == len(labels):
        return {"status": "suppressed", "reason": "insufficient_label_support"}
    preds = [1 if s >= 0.5 else 0 for s in scores]
    tp = sum(1 for p, y in zip(preds, labels, strict=True) if p == 1 and y == 1)
    fn = sum(1 for p, y in zip(preds, labels, strict=True) if p == 0 and y == 1)
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    return {
        "status": "available",
        "labeled_rows": len(pairs),
        "recall_at_0_5": recall,
        "note": "Confirmed degradation requires mature labels, not PSI alone",
    }
