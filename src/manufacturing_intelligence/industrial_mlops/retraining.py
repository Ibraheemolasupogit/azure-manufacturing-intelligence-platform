"""Bounded retraining demonstration — trigger, train, compare, promote or reject."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_mlops.model_artefact import (
    LinearScoringModel,
    export_linear_model,
    load_trusted_linear_model,
    train_fixture_linear_model,
)
from manufacturing_intelligence.industrial_mlops.monitoring import MonitoringReport

DEFAULT_RETRAINING_HOLDOUT_FRACTION = 0.25
MIN_RETRAINING_TRAIN_ROWS = 8
MIN_RETRAINING_EVAL_ROWS = 4


@dataclass(frozen=True)
class RetrainingDecision:
    triggered: bool
    eligible: bool
    challenger_version: str | None
    champion_version: str | None
    approved: bool
    reason_code: str
    comparison: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "triggered": self.triggered,
            "eligible": self.eligible,
            "challenger_version": self.challenger_version,
            "champion_version": self.champion_version,
            "approved": self.approved,
            "reason_code": self.reason_code,
            "comparison": self.comparison,
            "recorded_at_utc": datetime.now(tz=UTC).isoformat(),
            "automatic_production_promotion": False,
        }


def assess_retraining_eligibility(monitoring: MonitoringReport) -> tuple[bool, str]:
    if monitoring.drift_alerts:
        return True, "monitoring_drift_alert"
    perf = monitoring.performance_when_labeled
    if perf.get("status") == "available":
        recall = float(perf.get("recall_at_0_5", 1.0))
        if recall < 0.2:
            return True, "mature_label_recall_below_guardrail"
    return False, "no_trigger"


def partition_versioned_training_rows(
    rows: list[dict[str, Any]],
    *,
    holdout_fraction: float = DEFAULT_RETRAINING_HOLDOUT_FRACTION,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Chronological train/holdout split on versioned fixture rows (no shuffle)."""
    if len(rows) < MIN_RETRAINING_TRAIN_ROWS + MIN_RETRAINING_EVAL_ROWS:
        raise DataContractError("Insufficient rows for retraining train/eval partition")
    eval_count = max(MIN_RETRAINING_EVAL_ROWS, int(len(rows) * holdout_fraction))
    train_count = len(rows) - eval_count
    if train_count < MIN_RETRAINING_TRAIN_ROWS:
        raise DataContractError("Retraining train fold below minimum row count")
    return rows[:train_count], rows[train_count:]


def run_bounded_retraining(
    *,
    training_path: Path,
    training_input_sha256: str,
    feature_names: tuple[str, ...],
    champion_artefact_path: Path,
    challenger_version: str,
    output_artefact_path: Path,
    random_seed: int,
    monitoring: MonitoringReport,
    holdout_fraction: float = DEFAULT_RETRAINING_HOLDOUT_FRACTION,
) -> RetrainingDecision:
    triggered, trigger_reason = assess_retraining_eligibility(monitoring)
    if not triggered:
        return RetrainingDecision(
            triggered=False,
            eligible=False,
            challenger_version=None,
            champion_version=None,
            approved=False,
            reason_code=trigger_reason,
            comparison={},
        )
    rows = _load_training_rows(training_path)
    try:
        train_rows, eval_rows = partition_versioned_training_rows(
            rows,
            holdout_fraction=holdout_fraction,
        )
    except DataContractError:
        return RetrainingDecision(
            triggered=True,
            eligible=False,
            challenger_version=None,
            champion_version=None,
            approved=False,
            reason_code="insufficient_retraining_rows",
            comparison={},
        )
    train_matrix, train_labels = _rows_to_matrix(train_rows, feature_names)
    eval_matrix, _eval_labels = _rows_to_matrix(eval_rows, feature_names)
    challenger = train_fixture_linear_model(
        train_matrix,
        train_labels,
        feature_names,
        model_version=challenger_version,
        random_seed=random_seed + 1,
    )
    export_linear_model(challenger, output_artefact_path)
    challenger_sha = sha256_file(output_artefact_path)
    champion = load_trusted_linear_model(
        champion_artefact_path,
        expected_sha256=sha256_file(champion_artefact_path),
    )
    champ_score = _mean_prediction(champion, eval_matrix)
    chall_score = _mean_prediction(challenger, eval_matrix)
    comparison = {
        "champion_mean_score_holdout": champ_score,
        "challenger_mean_score_holdout": chall_score,
        "trigger_reason": trigger_reason,
        "policy": "challenger_must_improve_mean_score_on_holdout_fold",
        "training_input_path": str(training_path.resolve()),
        "training_input_sha256": training_input_sha256,
        "training_row_count": len(train_rows),
        "evaluation_row_count": len(eval_rows),
        "challenger_artefact_path": str(output_artefact_path.resolve()),
        "challenger_artefact_sha256": challenger_sha,
        "evaluation_partition": "chronological_tail_holdout",
    }
    approved = chall_score > champ_score
    if approved:
        reason = "challenger_improved_fixture_metric"
    else:
        reason = "challenger_rejected_worse_than_champion"
    return RetrainingDecision(
        triggered=True,
        eligible=True,
        challenger_version=challenger_version,
        champion_version=champion.model_version,
        approved=approved,
        reason_code=reason,
        comparison=comparison,
    )


def write_retraining_audit(path: Path, decision: RetrainingDecision) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(decision.to_dict(), indent=2, sort_keys=True), encoding="utf-8")


def _rows_to_matrix(
    rows: list[dict[str, Any]],
    feature_names: tuple[str, ...],
) -> tuple[np.ndarray, np.ndarray]:
    matrix = np.array(
        [[float(row["features"][name]) for name in feature_names] for row in rows],
        dtype=float,
    )
    labels = np.array([int(row["label"]) for row in rows], dtype=int)
    return matrix, labels


def _load_training_rows(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise DataContractError(f"Retraining input missing: {path}")
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _mean_prediction(model: LinearScoringModel, matrix: np.ndarray) -> float:
    scores: list[float] = []
    for row in matrix:
        feats = {str(n): float(v) for n, v in zip(model.feature_names, row, strict=True)}
        scores.append(model.predict_proba(feats))
    return float(np.mean(scores)) if scores else 0.0
