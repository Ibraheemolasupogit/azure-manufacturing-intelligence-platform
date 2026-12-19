"""Markdown reporting for experimentation runs."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def write_markdown_report(
    *,
    output_path: Path,
    run_id: str,
    m04_validity: dict[str, Any],
    rct_analysis: dict[str, Any],
    observational: dict[str, Any],
) -> None:
    primary = rct_analysis.get("primary_outcome", {})
    m04_rct_supported = m04_validity.get("m04_supports_randomized_maintenance_intervention")
    lines = [
        "# Industrial experimentation report (UPGRADE-M12)",
        "",
        f"Run id: `{run_id}`",
        "",
        "## Industrial question",
        "",
        "Does a revised preventive-maintenance policy reduce unplanned downtime without ",
        "disproportionate maintenance spend? **Synthetic simulator only — not a factory proof.**",
        "",
        "## M04 intervention validity",
        "",
        f"- M04 supports RCT: `{m04_rct_supported}`",
        f"- Policy: {m04_validity.get('counterfactual_fixture') or m04_validity.get('policy')}",
        "",
        "## RCT primary estimand",
        "",
    ]
    if primary.get("status") == "available":
        perm_p = rct_analysis.get("permutation_inference", {}).get("p_value")
        verdict = rct_analysis.get("predefined_decision", {}).get("verdict")
        mean_diff = primary.get("mean_difference_treatment_minus_control")
        lines.extend(
            [
                f"- Estimand: `{primary.get('estimand')}`",
                f"- Mean difference (intervention - control): **{mean_diff:.4f}** hours",
                f"- 95% CI: [{primary.get('ci_lower'):.4f}, {primary.get('ci_upper'):.4f}]",
                f"- Permutation p: {perm_p}",
                f"- Predefined verdict: `{verdict}`",
            ]
        )
    else:
        lines.append(f"- Primary analysis **suppressed**: {primary.get('reason_code')}")
    lines.extend(["", "## Observational causal demo", ""])
    if observational.get("status") == "available":
        adj = observational.get("adjusted_estimator", {})
        naive = observational.get("naive_associational_difference_hours")
        lines.extend(
            [
                f"- Status: `{observational.get('identification_status')}`",
                f"- Adjusted ATE (hours): {adj.get('ate_hours')}",
                f"- Naive associational difference: {naive}",
            ]
        )
    else:
        reason = observational.get("reason_code", observational.get("status"))
        lines.append(f"- Suppressed: `{reason}`")
    lines.extend(
        [
            "",
            "## Limitations",
            "",
            "- Local synthetic policy simulator; does not validate Azure or plant deployment.",
            "- No automatic maintenance execution or ROI guarantees.",
            "",
        ]
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
