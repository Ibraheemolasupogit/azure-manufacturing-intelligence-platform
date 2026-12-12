"""Human-readable analytical reports."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from manufacturing_intelligence.industrial_eda.definitions import (
    DISCLAIMER_OBSERVATIONAL,
    DISCLAIMER_SYNTHETIC,
)


def write_markdown_report(
    *,
    output_path: Path,
    run_id: str,
    studies: list[dict[str, Any]],
    summary: dict[str, Any],
) -> None:
    lines = [
        "# Industrial EDA analytical report",
        "",
        f"**Run ID:** `{run_id}`",
        "",
        "## Disclaimers",
        "",
        f"- {DISCLAIMER_SYNTHETIC}",
        f"- {DISCLAIMER_OBSERVATIONAL}",
        "",
        "## Run summary",
        "",
        f"- Studies executed: {summary.get('study_count', 0)}",
        f"- Production events rows: {summary.get('production_row_count', 'n/a')}",
        f"- Quality inspection rows: {summary.get('quality_row_count', 'n/a')}",
        "",
    ]
    for study in studies:
        lines.extend(
            [
                f"## {study.get('title', study.get('study_id', 'study'))}",
                "",
                f"- Study ID: `{study.get('study_id')}`",
                f"- Evidence class: {study.get('evidence_class')}",
            ]
        )
        unavailable = study.get("unavailable_analyses") or []
        if unavailable:
            lines.append("- Unavailable analyses:")
            for item in unavailable:
                lines.append(f"  - {item.get('analysis')}: {item.get('reason')}")
        limitations = study.get("limitations") or []
        if limitations:
            lines.append("- Limitations:")
            for item in limitations:
                lines.append(f"  - {item.get('code')}: {item.get('message')}")
        lines.append("")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_study_plots(
    *,
    plot_directory: Path,
    production_cycle_times: list[float],
) -> Path | None:
    if not production_cycle_times:
        return None
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    plot_directory.mkdir(parents=True, exist_ok=True)
    path = plot_directory / "production_cycle_time_histogram.png"
    fig, axis = plt.subplots(figsize=(6, 4))
    axis.hist(production_cycle_times, bins=min(30, max(5, len(production_cycle_times) // 5)))
    axis.set_title("Production cycle time (s) — synthetic portfolio")
    axis.set_xlabel("cycle_time_seconds")
    axis.set_ylabel("count")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path
