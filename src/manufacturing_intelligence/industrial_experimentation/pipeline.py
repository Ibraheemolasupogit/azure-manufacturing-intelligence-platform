"""Industrial experimentation pipeline orchestration."""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.exceptions import PipelineExecutionError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_experimentation.analysis_observational import (
    analyze_observational_case,
)
from manufacturing_intelligence.industrial_experimentation.analysis_rct import (
    analyze_rct,
    verify_no_treatment_leakage,
)
from manufacturing_intelligence.industrial_experimentation.config import (
    load_industrial_experimentation_config,
)
from manufacturing_intelligence.industrial_experimentation.m04_validity import (
    inspect_m04_intervention_validity,
)
from manufacturing_intelligence.industrial_experimentation.manifest import write_manifest
from manufacturing_intelligence.industrial_experimentation.policy_simulator import (
    simulate_observational_cohort,
    simulate_policy_outcomes,
    write_outcomes_jsonl,
    write_simulator_assumptions,
)
from manufacturing_intelligence.industrial_experimentation.randomization import (
    assign_treatments,
    load_assignment_manifest,
    write_assignment_manifest,
)
from manufacturing_intelligence.industrial_experimentation.reporting import write_markdown_report
from manufacturing_intelligence.industrial_experimentation.run_identity import (
    experimentation_run_id,
)


@dataclass(frozen=True)
class IndustrialExperimentationResult:
    run_id: str
    output_directory: Path
    machine_count: int


def run_industrial_experimentation(
    config_path: Path | None = None,
    *,
    output_directory: Path | None = None,
    overwrite: bool | None = None,
) -> IndustrialExperimentationResult:
    config = load_industrial_experimentation_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    allow_overwrite = config.paths.overwrite if overwrite is None else overwrite
    if out_dir.exists() and any(out_dir.iterdir()) and not allow_overwrite:
        raise PipelineExecutionError(
            f"Output directory is not empty: {out_dir}. Pass overwrite=True to replace."
        )
    if allow_overwrite and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    m04_validity = inspect_m04_intervention_validity(config.paths.m04_reliability_observations_path)
    input_hashes: dict[str, str] = {"m04_validity_note": _hash_json(m04_validity)}
    m04_path = config.paths.m04_reliability_observations_path
    if m04_path and m04_path.is_file():
        input_hashes["m04_reliability_observations_readonly"] = sha256_file(m04_path)

    assignment_path = out_dir / "experiment" / "assignment_manifest.json"
    assignments = assign_treatments(
        config.machine_count,
        machines_per_cluster=config.machines_per_cluster,
        random_seed=config.random_seed,
    )
    write_assignment_manifest(assignment_path, assignments)
    input_hashes["assignment_manifest"] = sha256_file(assignment_path)

    assumptions_path = out_dir / "experiment" / "simulator_assumptions.json"
    write_simulator_assumptions(assumptions_path, config)

    outcomes = simulate_policy_outcomes(config, load_assignment_manifest(assignment_path))
    verify_no_treatment_leakage(outcomes)
    outcomes_path = out_dir / "experiment" / "machine_outcomes.jsonl"
    write_outcomes_jsonl(outcomes_path, outcomes)

    rct_analysis = analyze_rct(outcomes, config)
    observational: dict[str, Any] = {"status": "skipped", "reason_code": "disabled_by_config"}
    if config.run_observational_case_study:
        obs_records = simulate_observational_cohort(config)
        observational = analyze_observational_case(obs_records)
        obs_path = out_dir / "experiment" / "observational_cohort.jsonl"
        obs_path.write_text(
            "\n".join(json.dumps(asdict(row), sort_keys=True) for row in obs_records),
            encoding="utf-8",
        )

    limitation_register = _limitation_register(m04_validity, rct_analysis, observational)
    _write_json(out_dir / "summaries" / "rct_analysis.json", rct_analysis)
    _write_json(out_dir / "summaries" / "observational_causal.json", observational)
    _write_json(out_dir / "summaries" / "m04_intervention_validity.json", m04_validity)
    _write_json(out_dir / "reports" / "assumption_limitation_register.json", limitation_register)

    machine_table = out_dir / "tables" / "machine_level_outcomes.csv"
    _write_machine_csv(machine_table, outcomes)

    runtime_metadata = {
        "executed_at_utc": datetime.now(tz=UTC).isoformat(),
        "python_profile": config.profile_version,
    }
    run_id = experimentation_run_id(
        config,
        assignment_manifest_path=assignment_path,
        input_hashes=input_hashes,
    )
    report_path = out_dir / "reports" / "industrial_experimentation_report.md"
    if config.write_markdown_report:
        write_markdown_report(
            output_path=report_path,
            run_id=run_id,
            m04_validity=m04_validity,
            rct_analysis=rct_analysis,
            observational=observational,
        )

    experiment_summary = {
        "machine_count": len(outcomes),
        "primary_mean_difference_hours": rct_analysis.get("primary_outcome", {}).get(
            "mean_difference_treatment_minus_control"
        ),
        "predefined_verdict": rct_analysis.get("predefined_decision", {}).get("verdict"),
        "m04_randomized_intervention_supported": m04_validity.get(
            "m04_supports_randomized_maintenance_intervention"
        ),
    }
    artefact_paths: dict[str, Path] = {
        "assignment_manifest": assignment_path,
        "simulator_assumptions": assumptions_path,
        "machine_outcomes": outcomes_path,
        "machine_level_outcomes_csv": machine_table,
        "rct_analysis": out_dir / "summaries" / "rct_analysis.json",
        "observational_causal": out_dir / "summaries" / "observational_causal.json",
        "m04_intervention_validity": out_dir / "summaries" / "m04_intervention_validity.json",
        "assumption_limitation_register": (
            out_dir / "reports" / "assumption_limitation_register.json"
        ),
    }
    if config.write_markdown_report:
        artefact_paths["industrial_experimentation_report"] = report_path

    write_manifest(
        config,
        run_id=run_id,
        input_hashes=input_hashes,
        artefact_paths=artefact_paths,
        output_directory=out_dir,
        runtime_metadata=runtime_metadata,
        experiment_summary=experiment_summary,
    )
    return IndustrialExperimentationResult(
        run_id=run_id,
        output_directory=out_dir,
        machine_count=len(outcomes),
    )


def _hash_json(payload: dict[str, Any]) -> str:
    import hashlib

    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def _write_machine_csv(path: Path, outcomes: list[Any]) -> None:
    import csv

    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(outcomes[0]).keys()) if outcomes else []
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in outcomes:
            writer.writerow(asdict(item))


def _limitation_register(
    m04_validity: dict[str, Any],
    rct_analysis: dict[str, Any],
    observational: dict[str, Any],
) -> dict[str, Any]:
    return {
        "m04_counterfactual_validity": m04_validity,
        "rct_limitations": rct_analysis.get("limitations", []),
        "observational_limitations": observational.get("limitations", []),
        "exposure_policy": (
            "Do not use M04 operational_exposure_hours as trusted denominator (TD-M04-EXPOSURE)."
        ),
        "integrity_policies": [
            "No post-treatment confounder adjustment in RCT",
            "Machine-level outcomes only (no hourly pseudoreplication)",
            "Tampered manifests rejected by validate-existing-run",
        ],
    }
