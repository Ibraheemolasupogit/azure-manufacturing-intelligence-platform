"""Markdown reporting for failure-risk evaluation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from manufacturing_intelligence.industrial_failure_risk.config import FailureRiskConfig
from manufacturing_intelligence.industrial_failure_risk.definitions import DISCLAIMER_SYNTHETIC


def write_markdown_report(
    *,
    output_path: Path,
    run_id: str,
    config: FailureRiskConfig,
    label_policy: dict[str, Any],
    attrition: dict[str, Any],
    comparison: list[dict[str, Any]],
    claim: dict[str, Any],
) -> None:
    lines = [
        "# Industrial failure-risk evaluation report",
        "",
        f"**Run ID:** `{run_id}`",
        "",
        DISCLAIMER_SYNTHETIC,
        "",
        "## Prediction target",
        "",
        f"- Horizon (hours): **{config.evaluation.prediction_horizon_hours}**",
        f"- Decision threshold: **{config.models.decision_threshold}**",
        f"- Label policy: `{label_policy.get('description')}`",
        "",
        "## Cohort attrition",
        "",
        f"- Scored rows: {attrition.get('total_scored_rows')}",
        f"- Train-eligible rows: {attrition.get('train_eligible_rows')}",
        f"- Eval-eligible rows: {attrition.get('evaluation_eligible_rows')}",
        f"- Independent machines: {attrition.get('independent_machines')}",
        "",
        "## Model comparison (held-out)",
        "",
    ]
    for row in comparison:
        lines.append(
            f"- `{row.get('model')}` status={row.get('status')} "
            f"PR-AUC={row.get('pr_auc')} F1={row.get('f1')} alerts={row.get('alert_rate')}"
        )
    lines.extend(
        [
            "",
            "## Outperform claim",
            "",
            f"- Status: `{claim.get('status')}` ({claim.get('reason')})",
            "",
        ]
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
