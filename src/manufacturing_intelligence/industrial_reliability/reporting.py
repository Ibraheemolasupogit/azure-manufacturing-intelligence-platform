"""Markdown reporting for industrial reliability pilots."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from manufacturing_intelligence.industrial_reliability.definitions import (
    DISCLAIMER_ORACLE_LABELS,
    DISCLAIMER_SYNTHETIC,
)


def write_markdown_report(
    *,
    output_path: Path,
    run_id: str,
    cohort_summary: dict[str, Any],
    kaplan_meier: dict[str, Any],
    weibull: dict[str, Any],
    maintenance_metrics: dict[str, Any],
    rul: dict[str, Any],
) -> None:
    lines = [
        "# Industrial reliability pilot report",
        "",
        f"**Run ID:** `{run_id}`",
        "",
        "## Data boundary",
        "",
        f"- {DISCLAIMER_SYNTHETIC}",
        f"- {DISCLAIMER_ORACLE_LABELS}",
        "",
        "## Cohort",
        "",
        f"- Episodes: **{cohort_summary.get('episode_count')}**",
        f"- Failures: **{cohort_summary.get('failure_count')}**",
        f"- Right-censored: **{cohort_summary.get('censored_count')}**",
        f"- Statistical unit: `{cohort_summary.get('statistical_unit')}`",
        f"- Exposure unit: `{cohort_summary.get('exposure_unit')}`",
        "",
        cohort_summary.get("maintenance_reset_assumption", ""),
        "",
        "## Kaplan-Meier",
        "",
        f"- Status: `{kaplan_meier.get('status')}`",
        f"- Events: {kaplan_meier.get('event_count')}",
        f"- RMST (hours): {kaplan_meier.get('rmst_hours')} "
        f"(horizon {kaplan_meier.get('rmst_horizon_hours')})",
        f"- Median survival (hours): {kaplan_meier.get('median_survival_hours')}",
        "",
        "## Weibull pilot",
        "",
        f"- Status: `{weibull.get('status')}`",
        f"- Shape: {weibull.get('shape')}",
        f"- Scale: {weibull.get('scale')}",
    ]
    if weibull.get("reason_code"):
        lines.append(f"- Suppression: `{weibull.get('reason_code')}` — {weibull.get('message')}")
    lines.extend(
        [
            "",
            "## Maintenance and incidence metrics",
            "",
            f"- Operational exposure justified: {_exposure_justified(maintenance_metrics)}",
            f"- Observed incidence (per operational hour): "
            f"{maintenance_metrics.get('observed_failure_incidence_per_operational_hour')} "
            f"({maintenance_metrics.get('incidence_suppression_reason')})",
            f"- First-failure incidence (per calendar hour at risk): "
            f"{maintenance_metrics.get('observed_first_failure_incidence_per_calendar_hour_at_risk')}",
            f"- Calendar time at risk (hours): "
            f"{maintenance_metrics.get('total_calendar_time_at_risk_hours')}",
            f"- MTBF: {maintenance_metrics.get('mtbf_hours')} "
            f"({maintenance_metrics.get('mtbf_suppression_reason')})",
            f"- MTTR (corrective only): {maintenance_metrics.get('mttr_hours')} "
            f"({maintenance_metrics.get('mttr_suppression_reason')})",
            f"- MTTR provenance: {maintenance_metrics.get('mttr_provenance', 'n/a')}",
            "",
            "## RUL pilot",
            "",
            f"- Status: `{rul.get('status')}`",
            f"- Method: {rul.get('method', rul.get('reason', 'n/a'))}",
            f"- Landmark (hours): {rul.get('landmark_hours')}",
            "",
        ]
    )
    limitations = _collect_limitations(kaplan_meier, weibull, rul)
    if limitations:
        lines.append("## Limitations")
        lines.append("")
        for item in limitations:
            lines.append(f"- `{item.get('code')}`: {item.get('message')}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _exposure_justified(maintenance_metrics: dict[str, Any]) -> Any:
    audit = maintenance_metrics.get("exposure_audit") or {}
    return audit.get("operational_exposure_justified")


def _collect_limitations(*payloads: dict[str, Any]) -> list[dict[str, str]]:
    collected: list[dict[str, str]] = []
    for payload in payloads:
        for item in payload.get("limitations") or []:
            if isinstance(item, dict) and item.get("code"):
                collected.append(
                    {"code": str(item["code"]), "message": str(item.get("message", ""))}
                )
    return collected
