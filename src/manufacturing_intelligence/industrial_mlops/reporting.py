"""Markdown reporting for MLOps lifecycle demonstrations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from manufacturing_intelligence.industrial_mlops.config import MlopsConfig
from manufacturing_intelligence.industrial_mlops.definitions import DISCLAIMER_LOCAL_MLOPS


def write_markdown_report(
    *,
    output_path: Path,
    run_id: str,
    config: MlopsConfig,
    lifecycle_summary: dict[str, Any],
) -> None:
    m10 = lifecycle_summary.get("m10_candidate", {})
    lines = [
        "# Industrial MLOps lifecycle report",
        "",
        f"**Run ID:** `{run_id}`",
        f"**Profile:** `{config.profile_version}`",
        "",
        DISCLAIMER_LOCAL_MLOPS,
        "",
        "## Fixture champion",
        "",
        f"- Promoted: **{lifecycle_summary.get('fixture_champion_promoted')}**",
        f"- Approved champion: `{lifecycle_summary.get('approved_champion_version')}`",
        "",
        "## M10 candidate disposition",
        "",
        f"- Status: `{m10.get('status')}`",
        f"- Promotion approved: `{m10.get('promotion_approved')}`",
        f"- Reason: `{m10.get('reason_code')}`",
        "",
        "## Retraining",
        "",
        f"- Triggered: `{lifecycle_summary.get('retraining', {}).get('triggered')}`",
        f"- Retrain compare approved: `{lifecycle_summary.get('retraining', {}).get('approved')}`",
        f"- Challenger promotion: `{lifecycle_summary.get('challenger_promotion_approved')}`",
        "",
        "## Champion transition (v1 → v2 → rollback v1)",
        "",
        f"- Final champion: "
        f"`{lifecycle_summary.get('champion_transition', {}).get('final_champion_version')}`",
        "",
        "## Gate C'",
        "",
        "- **Incomplete** — deferred UPGRADE-M16/M17 integration required.",
        "",
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
