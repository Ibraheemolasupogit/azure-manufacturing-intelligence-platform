"""Prespecified model promotion criteria — demonstration vs production."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from manufacturing_intelligence.industrial_mlops.definitions import (
    APPROVAL_KIND_DEMONSTRATION,
    APPROVAL_KIND_PRODUCTION,
    PROMOTION_POLICY_VERSION,
)


@dataclass(frozen=True)
class PromotionCriteria:
    policy_version: str
    min_evaluation_pr_auc: float
    min_recall_at_decision_threshold: float
    min_alert_rate_when_eval_positives: float
    max_ece: float
    require_mature_evaluation_rows: bool
    require_integrity_valid: bool


@dataclass(frozen=True)
class PromotionDecision:
    approved: bool
    approval_kind: str | None
    reason_code: str
    criteria_version: str
    details: dict[str, Any]


def default_promotion_criteria() -> PromotionCriteria:
    return PromotionCriteria(
        policy_version=PROMOTION_POLICY_VERSION,
        min_evaluation_pr_auc=0.03,
        min_recall_at_decision_threshold=0.05,
        min_alert_rate_when_eval_positives=0.01,
        max_ece=0.25,
        require_mature_evaluation_rows=True,
        require_integrity_valid=True,
    )


def evaluate_promotion(
    criteria: PromotionCriteria,
    *,
    evaluation_metrics: dict[str, Any],
    integrity_valid: bool,
    approval_kind: str,
) -> PromotionDecision:
    if approval_kind == APPROVAL_KIND_PRODUCTION:
        return PromotionDecision(
            approved=False,
            approval_kind=None,
            reason_code="production_deployment_not_authorised_m13",
            criteria_version=criteria.policy_version,
            details={"note": "Use demonstration_approval only in UPGRADE-M13"},
        )
    if approval_kind != APPROVAL_KIND_DEMONSTRATION:
        return PromotionDecision(
            approved=False,
            approval_kind=None,
            reason_code="unknown_approval_kind",
            criteria_version=criteria.policy_version,
            details={},
        )
    if criteria.require_integrity_valid and not integrity_valid:
        return PromotionDecision(
            approved=False,
            approval_kind=None,
            reason_code="artefact_integrity_failed",
            criteria_version=criteria.policy_version,
            details={},
        )
    status = str(evaluation_metrics.get("status", "unknown"))
    mature_rows = int(evaluation_metrics.get("mature_evaluation_rows", 0))
    eval_positives = int(evaluation_metrics.get("evaluation_positives", 0))
    if criteria.require_mature_evaluation_rows and mature_rows < 1:
        return PromotionDecision(
            approved=False,
            approval_kind=None,
            reason_code="no_mature_evaluation_rows",
            criteria_version=criteria.policy_version,
            details={"mature_evaluation_rows": mature_rows, "status": status},
        )
    if status == "suppressed":
        return PromotionDecision(
            approved=False,
            approval_kind=None,
            reason_code=str(evaluation_metrics.get("reason_code", "metrics_suppressed")),
            criteria_version=criteria.policy_version,
            details=evaluation_metrics,
        )
    pr_auc = _optional_float(evaluation_metrics.get("pr_auc"))
    recall = _optional_float(evaluation_metrics.get("recall"))
    alert_rate = _optional_float(evaluation_metrics.get("alert_rate"))
    ece = _optional_float(evaluation_metrics.get("ece"))
    if pr_auc is None or pr_auc < criteria.min_evaluation_pr_auc:
        return PromotionDecision(
            approved=False,
            approval_kind=None,
            reason_code="prespecified_pr_auc_not_met",
            criteria_version=criteria.policy_version,
            details={"pr_auc": pr_auc, "threshold": criteria.min_evaluation_pr_auc},
        )
    if recall is None or recall < criteria.min_recall_at_decision_threshold:
        return PromotionDecision(
            approved=False,
            approval_kind=None,
            reason_code="prespecified_recall_not_met",
            criteria_version=criteria.policy_version,
            details={"recall": recall, "threshold": criteria.min_recall_at_decision_threshold},
        )
    if eval_positives > 0 and (
        alert_rate is None or alert_rate < criteria.min_alert_rate_when_eval_positives
    ):
        return PromotionDecision(
            approved=False,
            approval_kind=None,
            reason_code="prespecified_alert_rate_not_met",
            criteria_version=criteria.policy_version,
            details={
                "alert_rate": alert_rate,
                "evaluation_positives": eval_positives,
                "threshold": criteria.min_alert_rate_when_eval_positives,
            },
        )
    if ece is not None and ece > criteria.max_ece:
        return PromotionDecision(
            approved=False,
            approval_kind=None,
            reason_code="prespecified_ece_exceeded",
            criteria_version=criteria.policy_version,
            details={"ece": ece, "threshold": criteria.max_ece},
        )
    return PromotionDecision(
        approved=True,
        approval_kind=APPROVAL_KIND_DEMONSTRATION,
        reason_code="prespecified_criteria_met",
        criteria_version=criteria.policy_version,
        details={
            "pr_auc": pr_auc,
            "recall": recall,
            "alert_rate": alert_rate,
            "ece": ece,
        },
    )


def _optional_float(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None
