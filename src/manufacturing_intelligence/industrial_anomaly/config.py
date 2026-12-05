"""Configuration for industrial anomaly evaluation runs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError
from manufacturing_intelligence.common.paths import project_root, resolve_project_path
from manufacturing_intelligence.features.industrial import IndustrialFeatureSettings


@dataclass(frozen=True)
class AnomalyEvaluationPaths:
    telemetry_path: Path
    labels_path: Path
    fault_manifest_path: Path | None
    output_directory: Path
    report_path: Path
    overwrite: bool


@dataclass(frozen=True)
class PartitionSettings:
    train_fraction: float
    calibration_fraction: float
    unseen_asset_fraction: float


@dataclass(frozen=True)
class EvaluationLabelSettings:
    """Retrospective anomaly label maturity (M05A); does not affect model fitting."""

    observation_window_end: str | None
    evaluation_cutoff: str | None


@dataclass(frozen=True)
class AnomalyModelSettings:
    random_seed: int
    contamination: float
    n_estimators: int
    initial_robust_z_threshold: float
    calibration_target_false_positive_rate: float
    enable_batch_diagnostic: bool


@dataclass(frozen=True)
class AnomalyEvaluationConfig:
    profile_version: str
    paths: AnomalyEvaluationPaths
    features: IndustrialFeatureSettings
    partitioning: PartitionSettings
    models: AnomalyModelSettings
    evaluation: EvaluationLabelSettings


def load_anomaly_evaluation_config(path: Path | None = None) -> AnomalyEvaluationConfig:
    config_path = path or (project_root() / "configs" / "anomaly_evaluation_ci.yaml")
    payload = _read_yaml(config_path)
    section = payload.get("anomaly_evaluation")
    if not isinstance(section, dict):
        raise ConfigurationError("Config must contain an anomaly_evaluation section")
    features_section = section.get("features", {})
    partitioning_section = section.get("partitioning", {})
    models_section = section.get("models", {})
    evaluation_section = section.get("evaluation", {})
    output_dir = resolve_project_path(str(section["output_directory"]))
    report_name = str(section.get("report_filename", "anomaly_evaluation_report.json"))
    paths = AnomalyEvaluationPaths(
        telemetry_path=resolve_project_path(str(section["telemetry_path"])),
        labels_path=resolve_project_path(str(section["labels_path"])),
        fault_manifest_path=_optional_path(section.get("fault_manifest_path")),
        output_directory=output_dir,
        report_path=output_dir / report_name,
        overwrite=bool(section.get("overwrite", False)),
    )
    features = IndustrialFeatureSettings(
        asset_grain=_tuple_str(
            features_section.get("asset_grain"),
            ("machine_id", "sensor_type", "measurement_unit"),
        ),
        lag_steps=_tuple_int(features_section.get("lag_steps"), (1, 2)),
        rolling_windows=_tuple_int(features_section.get("rolling_windows"), (3, 5)),
        minimum_warmup_observations=int(features_section.get("minimum_warmup_observations", 3)),
        duplicate_timestamp_policy=str(
            features_section.get("duplicate_timestamp_policy", "keep_last")
        ),
    )
    partitioning = PartitionSettings(
        train_fraction=float(partitioning_section.get("train_fraction", 0.5)),
        calibration_fraction=float(partitioning_section.get("calibration_fraction", 0.2)),
        unseen_asset_fraction=float(partitioning_section.get("unseen_asset_fraction", 0.0)),
    )
    models = AnomalyModelSettings(
        random_seed=int(models_section.get("random_seed", section.get("random_seed", 2026120505))),
        contamination=float(models_section.get("contamination", 0.05)),
        n_estimators=int(models_section.get("n_estimators", 50)),
        initial_robust_z_threshold=float(models_section.get("initial_robust_z_threshold", 3.5)),
        calibration_target_false_positive_rate=float(
            models_section.get("calibration_target_false_positive_rate", 0.05)
        ),
        enable_batch_diagnostic=bool(models_section.get("enable_batch_diagnostic", True)),
    )
    evaluation = EvaluationLabelSettings(
        observation_window_end=_optional_str(evaluation_section.get("observation_window_end")),
        evaluation_cutoff=_optional_str(evaluation_section.get("evaluation_cutoff")),
    )
    return AnomalyEvaluationConfig(
        profile_version=str(section.get("profile_version", "unknown")),
        paths=paths,
        features=features,
        partitioning=partitioning,
        models=models,
        evaluation=evaluation,
    )


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def _optional_path(value: Any) -> Path | None:
    if value is None:
        return None
    return resolve_project_path(str(value))


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigurationError(f"Config file not found: {path}")
    with path.open(encoding="utf-8") as handle:
        payload = yaml.safe_load(handle) or {}
    if not isinstance(payload, dict):
        raise ConfigurationError(f"Config root must be a mapping: {path}")
    return payload


def _tuple_str(value: Any, default: tuple[str, ...]) -> tuple[str, ...]:
    if not value:
        return default
    return tuple(str(item) for item in value)


def _tuple_int(value: Any, default: tuple[int, ...]) -> tuple[int, ...]:
    if not value:
        return default
    return tuple(int(item) for item in value)
