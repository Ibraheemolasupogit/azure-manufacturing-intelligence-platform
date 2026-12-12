"""Industrial EDA pipeline orchestration."""

from __future__ import annotations

import csv
import json
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.exceptions import PipelineExecutionError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_eda.config import (
    load_industrial_eda_config,
)
from manufacturing_intelligence.industrial_eda.io import (
    load_production_dataframe,
    load_quality_checks,
)
from manufacturing_intelligence.industrial_eda.manifest import write_manifest
from manufacturing_intelligence.industrial_eda.reporting import (
    write_markdown_report,
    write_study_plots,
)
from manufacturing_intelligence.industrial_eda.run_identity import eda_run_id
from manufacturing_intelligence.industrial_eda.serialize import to_json_safe
from manufacturing_intelligence.industrial_eda.studies import (
    run_cross_domain_study,
    run_equipment_telemetry_study,
    run_manufacturing_quality_study,
    run_production_performance_study,
)


@dataclass(frozen=True)
class IndustrialEdaResult:
    run_id: str
    output_directory: Path
    study_count: int


def run_industrial_eda(
    config_path: Path | None = None,
    *,
    output_directory: Path | None = None,
    overwrite: bool | None = None,
) -> IndustrialEdaResult:
    config = load_industrial_eda_config(config_path)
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
        "production_events": sha256_file(config.paths.production_events_path),
        "quality_checks": sha256_file(config.paths.quality_checks_path),
    }
    if config.paths.fault_telemetry_path and config.paths.fault_telemetry_path.is_file():
        input_hashes["fault_telemetry"] = sha256_file(config.paths.fault_telemetry_path)
    if config.paths.fault_labels_path and config.paths.fault_labels_path.is_file():
        input_hashes["fault_labels"] = sha256_file(config.paths.fault_labels_path)
    if (
        config.paths.manufacturing_kpi_directory
        and (config.paths.manufacturing_kpi_directory / "kpi_validation_report.json").is_file()
    ):
        input_hashes["manufacturing_kpi_report"] = sha256_file(
            config.paths.manufacturing_kpi_directory / "kpi_validation_report.json"
        )

    production_frame, _ = load_production_dataframe(config.paths.production_events_path)
    quality_frame, _ = load_quality_checks(config.paths.quality_checks_path)

    studies = [
        run_production_performance_study(
            config.paths.production_events_path,
            kpi_directory=config.paths.manufacturing_kpi_directory,
        ),
        run_manufacturing_quality_study(
            config.paths.quality_checks_path,
            quality_analytics_directory=config.paths.quality_analytics_directory,
        ),
        run_equipment_telemetry_study(
            config.paths.fault_telemetry_path,
            config.paths.fault_labels_path,
        ),
        run_cross_domain_study(
            config.paths.production_events_path,
            config.paths.quality_checks_path,
            config.paths.fault_telemetry_path,
        ),
    ]
    study_mappings = [to_json_safe(study.to_mapping()) for study in studies]
    studies_path = out_dir / "studies" / "industrial_eda_studies.json"
    studies_path.parent.mkdir(parents=True, exist_ok=True)
    studies_path.write_text(json.dumps(study_mappings, indent=2, sort_keys=True), encoding="utf-8")

    summary_csv = out_dir / "summaries" / "descriptive_highlights.csv"
    _write_descriptive_csv(summary_csv, study_mappings)

    runtime_metadata = {
        "executed_at_utc": datetime.now(tz=UTC).isoformat(),
        "python_profile": config.profile_version,
    }
    run_id = eda_run_id(config, input_hashes)
    report_path = out_dir / "reports" / "industrial_eda_report.md"
    if config.write_markdown_report:
        write_markdown_report(
            output_path=report_path,
            run_id=run_id,
            studies=study_mappings,
            summary={
                "study_count": len(studies),
                "production_row_count": len(production_frame),
                "quality_row_count": len(quality_frame),
            },
        )

    artefact_paths: dict[str, Path] = {
        "industrial_eda_studies": studies_path,
        "descriptive_highlights": summary_csv,
    }
    if config.write_markdown_report:
        artefact_paths["industrial_eda_report"] = report_path

    if config.write_plots:
        plot_path = write_study_plots(
            plot_directory=out_dir / "plots",
            production_cycle_times=production_frame["cycle_time_seconds"].astype(float).tolist(),
        )
        if plot_path is not None:
            artefact_paths["production_cycle_time_histogram"] = plot_path

    write_manifest(
        config,
        run_id=run_id,
        input_hashes=input_hashes,
        study_ids=[study.study_id for study in studies],
        artefact_paths=artefact_paths,
        output_directory=out_dir,
        runtime_metadata=runtime_metadata,
    )
    return IndustrialEdaResult(run_id=run_id, output_directory=out_dir, study_count=len(studies))


def _write_descriptive_csv(path: Path, studies: list[dict[str, Any]]) -> None:
    rows: list[dict[str, Any]] = []
    for study in studies:
        study_id = study.get("study_id")
        descriptive = study.get("descriptive", {})
        for key, value in descriptive.items():
            if isinstance(value, dict) and "count" in value and "mean" in value:
                rows.append(
                    {
                        "study_id": study_id,
                        "metric_key": key,
                        "count": value.get("count"),
                        "mean": value.get("mean"),
                        "median": value.get("median"),
                        "std_dev": value.get("std_dev"),
                    }
                )
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("study_id,metric_key,count,mean,median,std_dev\n", encoding="utf-8")
        return
    fieldnames = ["study_id", "metric_key", "count", "mean", "median", "std_dev"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
