"""Industrial reliability pipeline orchestration."""

from __future__ import annotations

import csv
import json
import shutil
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from manufacturing_intelligence.common.exceptions import PipelineExecutionError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_reliability.cohort import (
    build_reliability_cohort,
    load_jsonl,
)
from manufacturing_intelligence.industrial_reliability.config import (
    load_industrial_reliability_config,
)
from manufacturing_intelligence.industrial_reliability.kaplan_meier import kaplan_meier_estimate
from manufacturing_intelligence.industrial_reliability.manifest import write_manifest
from manufacturing_intelligence.industrial_reliability.metrics import summarize_maintenance_metrics
from manufacturing_intelligence.industrial_reliability.reporting import write_markdown_report
from manufacturing_intelligence.industrial_reliability.rul import conditional_rul_pilot
from manufacturing_intelligence.industrial_reliability.run_identity import reliability_run_id
from manufacturing_intelligence.industrial_reliability.weibull import fit_weibull_right_censored


@dataclass(frozen=True)
class IndustrialReliabilityResult:
    run_id: str
    output_directory: Path
    episode_count: int


def run_industrial_reliability(
    config_path: Path | None = None,
    *,
    output_directory: Path | None = None,
    overwrite: bool | None = None,
) -> IndustrialReliabilityResult:
    config = load_industrial_reliability_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    allow_overwrite = config.paths.overwrite if overwrite is None else overwrite
    if out_dir.exists() and any(out_dir.iterdir()) and not allow_overwrite:
        raise PipelineExecutionError(
            f"Output directory is not empty: {out_dir}. Pass overwrite=True to replace."
        )
    if allow_overwrite and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    input_hashes: dict[str, str] = {
        "reliability_observations": sha256_file(config.paths.reliability_observations_path),
        "failure_events": sha256_file(config.paths.failure_events_path),
        "maintenance_events": sha256_file(config.paths.maintenance_events_path),
    }
    if config.paths.fault_manifest_path and config.paths.fault_manifest_path.is_file():
        input_hashes["fault_generation_manifest"] = sha256_file(config.paths.fault_manifest_path)
    if config.paths.ground_truth_labels_path and config.paths.ground_truth_labels_path.is_file():
        input_hashes["ground_truth_labels_audit_only"] = sha256_file(
            config.paths.ground_truth_labels_path
        )

    episodes, cohort_summary = build_reliability_cohort(
        reliability_path=config.paths.reliability_observations_path,
        failure_events_path=config.paths.failure_events_path,
        maintenance_events_path=config.paths.maintenance_events_path,
        fault_manifest_path=config.paths.fault_manifest_path,
    )
    maintenance_rows = load_jsonl(config.paths.maintenance_events_path)

    durations = np.array([item.calendar_duration_hours for item in episodes], dtype=float)
    events = np.array([1 if item.event_observed else 0 for item in episodes], dtype=int)

    rmst_horizon = config.rmst_horizon_hours
    if rmst_horizon is None and len(durations):
        rmst_horizon = float(np.max(durations))

    km = kaplan_meier_estimate(
        durations,
        events,
        confidence_level=config.confidence_level,
        rmst_horizon=rmst_horizon,
        survival_horizons=list(config.survival_horizons_hours),
    )
    weibull = fit_weibull_right_censored(durations, events)
    maintenance_metrics = summarize_maintenance_metrics(episodes, maintenance_rows)
    rul = conditional_rul_pilot(
        durations,
        events,
        landmark_hours=config.rul_landmark_hours,
        remaining_horizon_hours=config.rul_remaining_horizon_hours,
        confidence_level=config.confidence_level,
    )

    cohort_path = out_dir / "cohort" / "reliability_episodes.json"
    cohort_path.parent.mkdir(parents=True, exist_ok=True)
    cohort_path.write_text(
        json.dumps([asdict(item) for item in episodes], indent=2, sort_keys=True),
        encoding="utf-8",
    )
    summary_cohort_path = out_dir / "cohort" / "cohort_summary.json"
    summary_cohort_path.write_text(
        json.dumps(cohort_summary, indent=2, sort_keys=True),
        encoding="utf-8",
    )

    km_path = out_dir / "summaries" / "kaplan_meier.json"
    weibull_path = out_dir / "summaries" / "weibull_fit.json"
    metrics_path = out_dir / "summaries" / "maintenance_metrics.json"
    rul_path = out_dir / "summaries" / "rul_pilot.json"
    for path, payload in (
        (km_path, km),
        (weibull_path, weibull),
        (metrics_path, maintenance_metrics),
        (rul_path, rul),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

    risk_csv = out_dir / "tables" / "kaplan_meier_risk_table.csv"
    survival_csv = out_dir / "tables" / "kaplan_meier_survival.csv"
    _write_km_tables(risk_csv, survival_csv, km)

    attrition_path = out_dir / "reports" / "cohort_attrition.json"
    attrition_path.parent.mkdir(parents=True, exist_ok=True)
    attrition_path.write_text(
        json.dumps(_attrition_report(episodes, cohort_summary), indent=2, sort_keys=True),
        encoding="utf-8",
    )

    report_path = out_dir / "reports" / "industrial_reliability_report.md"
    runtime_metadata = {
        "executed_at_utc": datetime.now(tz=UTC).isoformat(),
        "python_profile": config.profile_version,
    }
    run_id = reliability_run_id(config, input_hashes)
    if config.write_markdown_report:
        write_markdown_report(
            output_path=report_path,
            run_id=run_id,
            cohort_summary=cohort_summary,
            kaplan_meier=km,
            weibull=weibull,
            maintenance_metrics=maintenance_metrics,
            rul=rul,
        )

    artefact_paths: dict[str, Path] = {
        "reliability_episodes": cohort_path,
        "cohort_summary": summary_cohort_path,
        "kaplan_meier": km_path,
        "weibull_fit": weibull_path,
        "maintenance_metrics": metrics_path,
        "rul_pilot": rul_path,
        "kaplan_meier_risk_table": risk_csv,
        "kaplan_meier_survival_table": survival_csv,
        "cohort_attrition": attrition_path,
    }
    if config.write_markdown_report:
        artefact_paths["industrial_reliability_report"] = report_path

    write_manifest(
        config,
        run_id=run_id,
        input_hashes=input_hashes,
        artefact_paths=artefact_paths,
        output_directory=out_dir,
        runtime_metadata=runtime_metadata,
        cohort_summary=cohort_summary,
    )
    return IndustrialReliabilityResult(
        run_id=run_id,
        output_directory=out_dir,
        episode_count=len(episodes),
    )


def _write_km_tables(risk_csv: Path, survival_csv: Path, km: dict[str, Any]) -> None:
    risk_csv.parent.mkdir(parents=True, exist_ok=True)
    risk_rows = km.get("risk_table") or []
    with risk_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["time_hours", "at_risk", "events", "censored"])
        writer.writeheader()
        for row in risk_rows:
            writer.writerow(row)
    survival_rows = km.get("survival_curve") or []
    with survival_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["time_hours", "survival", "greenwood_se", "ci_lower", "ci_upper"],
        )
        writer.writeheader()
        for row in survival_rows:
            writer.writerow(row)


def _attrition_report(
    episodes: list[Any],
    cohort_summary: dict[str, Any],
) -> dict[str, Any]:
    return {
        "episode_count": cohort_summary.get("episode_count"),
        "failure_count": cohort_summary.get("failure_count"),
        "censored_count": cohort_summary.get("censored_count"),
        "censoring_reasons": _count_values(item.censoring_reason for item in episodes),
        "maintenance_intervention_count": sum(
            1 for item in episodes if item.maintenance_intervention
        ),
    }


def _count_values(values: Any) -> dict[str, int]:
    counts: dict[str, int] = {}
    for value in values:
        key = str(value)
        counts[key] = counts.get(key, 0) + 1
    return counts
