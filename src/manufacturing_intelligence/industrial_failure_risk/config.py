"""Configuration for industrial failure-risk runs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError
from manufacturing_intelligence.common.paths import project_root, resolve_project_path
from manufacturing_intelligence.features.industrial import IndustrialFeatureSettings


@dataclass(frozen=True)
class FailureRiskPaths:
    telemetry_path: Path
    labels_path: Path
    reliability_observations_path: Path
    fault_manifest_path: Path | None
    output_directory: Path
    overwrite: bool


@dataclass(frozen=True)
class FailureRiskPartitioning:
    train_fraction: float
    calibration_fraction: float
    unseen_asset_fraction: float


@dataclass(frozen=True)
class FailureRiskModels:
    random_seed: int
    decision_threshold: float
    calibration_method: str
    enable_random_forest: bool
    random_forest_estimators: int


@dataclass(frozen=True)
class FailureRiskEvaluation:
    prediction_horizon_hours: float
    observation_window_end: str | None
    evaluation_cutoff: str | None


@dataclass(frozen=True)
class FailureRiskConfig:
    profile_version: str
    features: IndustrialFeatureSettings
    partitioning: FailureRiskPartitioning
    models: FailureRiskModels
    evaluation: FailureRiskEvaluation
    paths: FailureRiskPaths
    write_markdown_report: bool


def load_failure_risk_config(path: Path | None = None) -> FailureRiskConfig:
    config_path = path or (project_root() / "configs" / "failure_risk_ci.yaml")
    payload = _read_yaml(config_path)
    section = payload.get("failure_risk")
    if not isinstance(section, dict):
        raise ConfigurationError("Config must contain a failure_risk section")
    features_payload = section.get("features") or {}
    features = IndustrialFeatureSettings(
        asset_grain=tuple(
            features_payload.get("asset_grain", ("machine_id", "sensor_type", "measurement_unit"))
        ),
        lag_steps=tuple(features_payload.get("lag_steps", (1, 2))),
        rolling_windows=tuple(features_payload.get("rolling_windows", (3, 5))),
        minimum_warmup_observations=int(features_payload.get("minimum_warmup_observations", 3)),
        duplicate_timestamp_policy=str(
            features_payload.get("duplicate_timestamp_policy", "keep_last")
        ),
    )
    partitioning_payload = section.get("partitioning") or {}
    models_payload = section.get("models") or {}
    evaluation_payload = section.get("evaluation") or {}
    paths_payload = section.get("paths") or {}
    return FailureRiskConfig(
        profile_version=str(section["profile_version"]),
        features=features,
        partitioning=FailureRiskPartitioning(
            train_fraction=float(partitioning_payload.get("train_fraction", 0.5)),
            calibration_fraction=float(partitioning_payload.get("calibration_fraction", 0.2)),
            unseen_asset_fraction=float(partitioning_payload.get("unseen_asset_fraction", 0.0)),
        ),
        models=FailureRiskModels(
            random_seed=int(models_payload.get("random_seed", 20261213)),
            decision_threshold=float(models_payload.get("decision_threshold", 0.5)),
            calibration_method=str(models_payload.get("calibration_method", "sigmoid")),
            enable_random_forest=bool(models_payload.get("enable_random_forest", True)),
            random_forest_estimators=int(models_payload.get("random_forest_estimators", 80)),
        ),
        evaluation=FailureRiskEvaluation(
            prediction_horizon_hours=float(
                evaluation_payload.get("prediction_horizon_hours", 48.0)
            ),
            observation_window_end=_optional_str(evaluation_payload.get("observation_window_end")),
            evaluation_cutoff=_optional_str(evaluation_payload.get("evaluation_cutoff")),
        ),
        paths=FailureRiskPaths(
            telemetry_path=resolve_project_path(str(paths_payload["telemetry_path"])),
            labels_path=resolve_project_path(str(paths_payload["labels_path"])),
            reliability_observations_path=resolve_project_path(
                str(paths_payload["reliability_observations_path"])
            ),
            fault_manifest_path=_optional_path(paths_payload.get("fault_manifest_path")),
            output_directory=resolve_project_path(str(paths_payload["output_directory"])),
            overwrite=bool(paths_payload.get("overwrite", False)),
        ),
        write_markdown_report=bool(section.get("write_markdown_report", True)),
    )


def _optional_path(value: Any) -> Path | None:
    if value is None:
        return None
    return resolve_project_path(str(value))


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigurationError(f"Config file not found: {path}")
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ConfigurationError(f"Config root must be a mapping: {path}")
    return payload
