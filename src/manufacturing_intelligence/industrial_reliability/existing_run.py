"""Validate existing industrial reliability outputs."""

from __future__ import annotations

import json
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_reliability.config import (
    load_industrial_reliability_config,
)
from manufacturing_intelligence.industrial_reliability.definitions import (
    RELIABILITY_FRAMEWORK_VERSION,
)


def validate_existing_run(config_path: Path | None, output_directory: Path | None) -> None:
    config = load_industrial_reliability_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    manifest_path = out_dir / "industrial_reliability_manifest.json"
    if not manifest_path.is_file():
        raise DataContractError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    analytical = manifest.get("analytical_evidence", manifest)
    if analytical.get("reliability_framework_version") != RELIABILITY_FRAMEWORK_VERSION:
        raise DataContractError("Reliability framework version mismatch in manifest")
    if analytical.get("synthetic_data_only") is not True:
        raise DataContractError("Manifest must declare synthetic_data_only=true")
    policy = analytical.get("oracle_label_policy", "")
    if "not_used_for_inference" not in str(policy):
        raise DataContractError("Manifest must declare oracle labels unused for inference")
    artefacts = analytical.get("artefacts", {})
    for name, metadata in artefacts.items():
        path = Path(str(metadata["path"]))
        if not path.is_file():
            raise DataContractError(f"Manifest artefact missing for {name}: {path}")
        if sha256_file(path) != str(metadata["sha256"]):
            raise DataContractError(f"Checksum mismatch for {name}: {path}")
    _validate_cohort_summary(analytical.get("cohort_summary", {}))
    _validate_summary_payload(out_dir / "summaries" / "kaplan_meier.json")
    _validate_summary_payload(out_dir / "summaries" / "weibull_fit.json")
    _validate_rul_no_oracle(out_dir / "summaries" / "rul_pilot.json")


def _validate_cohort_summary(summary: dict[str, object]) -> None:
    episode_count = _as_int(summary.get("episode_count"))
    failures = _as_int(summary.get("failure_count"))
    censored = _as_int(summary.get("censored_count"))
    if episode_count < 1:
        raise DataContractError("Cohort must contain at least one episode")
    if failures + censored != episode_count:
        raise DataContractError("Failures plus censored must equal episode count")


def _validate_summary_payload(path: Path) -> None:
    if not path.is_file():
        raise DataContractError(f"Missing summary payload: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or "status" not in payload:
        raise DataContractError(f"Invalid summary payload: {path}")


def _as_int(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return 0


def _validate_rul_no_oracle(path: Path) -> None:
    payload = json.loads(path.read_text(encoding="utf-8"))
    serialized = json.dumps(payload).lower()
    if "oracle_ttf" in serialized or "ground_truth_labels" in serialized:
        raise DataContractError("RUL payload must not reference oracle ground-truth labels")
    policy = payload.get("oracle_label_policy")
    if policy and "not_used" not in str(policy).lower():
        raise DataContractError("RUL oracle_label_policy must state labels are not used")
