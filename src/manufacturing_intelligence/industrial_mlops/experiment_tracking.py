"""Reproducible experiment metadata for training and registration."""

from __future__ import annotations

import contextlib
import json
import platform
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import version as pkg_version
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_mlops.definitions import (
    FEATURE_SCHEMA_VERSION,
    MLOPS_FRAMEWORK_VERSION,
)


@dataclass(frozen=True)
class ExperimentRecord:
    experiment_id: str
    dataset_version: str
    dataset_checksums: dict[str, str]
    feature_schema_version: str
    training_boundary: dict[str, Any]
    calibration_boundary: dict[str, Any]
    evaluation_boundary: dict[str, Any]
    model_parameters: dict[str, Any]
    random_seed: int
    environment_identity: dict[str, str]
    evaluation_metrics: dict[str, Any]
    limitations: list[str]
    model_artefact_sha256: str
    model_version: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "mlops_framework_version": MLOPS_FRAMEWORK_VERSION,
            "dataset_version": self.dataset_version,
            "dataset_checksums": self.dataset_checksums,
            "feature_schema_version": self.feature_schema_version,
            "training_boundary": self.training_boundary,
            "calibration_boundary": self.calibration_boundary,
            "evaluation_boundary": self.evaluation_boundary,
            "model_parameters": self.model_parameters,
            "random_seed": self.random_seed,
            "environment_identity": self.environment_identity,
            "evaluation_metrics": self.evaluation_metrics,
            "limitations": self.limitations,
            "model_artefact_sha256": self.model_artefact_sha256,
            "model_version": self.model_version,
            "recorded_at_utc": datetime.now(tz=UTC).isoformat(),
        }


def environment_identity() -> dict[str, str]:
    sklearn_ver = "unknown"
    with contextlib.suppress(Exception):
        sklearn_ver = pkg_version("scikit-learn")
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "scikit_learn_version": sklearn_ver,
    }


def write_experiment_record(path: Path, record: ExperimentRecord) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record.to_dict(), indent=2, sort_keys=True), encoding="utf-8")


def checksum_paths(paths: dict[str, Path]) -> dict[str, str]:
    return {name: sha256_file(path) for name, path in paths.items() if path.is_file()}


def build_fixture_experiment(
    *,
    experiment_id: str,
    model_version: str,
    artefact_path: Path,
    training_path: Path,
    random_seed: int,
    evaluation_metrics: dict[str, Any],
    dataset_version: str,
) -> ExperimentRecord:
    return ExperimentRecord(
        experiment_id=experiment_id,
        dataset_version=dataset_version,
        dataset_checksums=checksum_paths({"training_rows": training_path}),
        feature_schema_version=FEATURE_SCHEMA_VERSION,
        training_boundary={"kind": "fixture", "row_cap": "profile_defined"},
        calibration_boundary={"kind": "not_applicable_fixture"},
        evaluation_boundary={"kind": "held_out_fixture_fold"},
        model_parameters={"family": "linear_scoring_json_v1", "random_seed": random_seed},
        random_seed=random_seed,
        environment_identity=environment_identity(),
        evaluation_metrics=evaluation_metrics,
        limitations=[
            "Synthetic fixture training for CI and promotion path demonstration",
            "Not calibrated plant failure-risk performance",
        ],
        model_artefact_sha256=sha256_file(artefact_path),
        model_version=model_version,
    )
