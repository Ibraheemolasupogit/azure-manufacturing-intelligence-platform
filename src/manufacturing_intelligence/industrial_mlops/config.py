"""Configuration for industrial MLOps lifecycle runs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError
from manufacturing_intelligence.common.paths import project_root, resolve_project_path
from manufacturing_intelligence.industrial_mlops.definitions import PROMOTION_POLICY_VERSION
from manufacturing_intelligence.industrial_mlops.promotion_policy import PromotionCriteria


@dataclass(frozen=True)
class MlopsPaths:
    output_directory: Path
    overwrite: bool
    fixture_training_path: Path
    fixture_reference_monitoring_path: Path
    fixture_current_monitoring_path: Path
    fixture_feature_names_path: Path
    m10_failure_risk_run_directory: Path | None


@dataclass(frozen=True)
class MlopsTraining:
    random_seed: int
    champion_fixture_version: str
    successor_fixture_version: str
    challenger_fixture_version: str
    dataset_version: str
    retraining_holdout_fraction: float


@dataclass(frozen=True)
class MlopsConfig:
    profile_version: str
    promotion: PromotionCriteria
    training: MlopsTraining
    paths: MlopsPaths
    write_markdown_report: bool
    run_m10_candidate_registration: bool


def load_industrial_mlops_config(path: Path | None = None) -> MlopsConfig:
    config_path = path or (project_root() / "configs" / "industrial_mlops_ci.yaml")
    payload = _read_yaml(config_path)
    section = payload.get("industrial_mlops")
    if not isinstance(section, dict):
        raise ConfigurationError("Config must contain an industrial_mlops section")
    promotion_payload = section.get("promotion_policy") or {}
    training_payload = section.get("training") or {}
    paths_payload = section.get("paths") or {}
    m10_dir = paths_payload.get("m10_failure_risk_run_directory")
    promotion = PromotionCriteria(
        policy_version=str(promotion_payload.get("policy_version", PROMOTION_POLICY_VERSION)),
        min_evaluation_pr_auc=float(promotion_payload.get("min_evaluation_pr_auc", 0.03)),
        min_recall_at_decision_threshold=float(
            promotion_payload.get("min_recall_at_decision_threshold", 0.05)
        ),
        min_alert_rate_when_eval_positives=float(
            promotion_payload.get("min_alert_rate_when_eval_positives", 0.01)
        ),
        max_ece=float(promotion_payload.get("max_ece", 0.25)),
        require_mature_evaluation_rows=bool(
            promotion_payload.get("require_mature_evaluation_rows", True)
        ),
        require_integrity_valid=bool(promotion_payload.get("require_integrity_valid", True)),
    )
    paths = MlopsPaths(
        output_directory=resolve_project_path(_required_str(paths_payload, "output_directory")),
        overwrite=bool(paths_payload.get("overwrite", False)),
        fixture_training_path=resolve_project_path(
            _required_str(paths_payload, "fixture_training_path")
        ),
        fixture_reference_monitoring_path=resolve_project_path(
            _required_str(paths_payload, "fixture_reference_monitoring_path")
        ),
        fixture_current_monitoring_path=resolve_project_path(
            _required_str(paths_payload, "fixture_current_monitoring_path")
        ),
        fixture_feature_names_path=resolve_project_path(
            _required_str(paths_payload, "fixture_feature_names_path")
        ),
        m10_failure_risk_run_directory=(resolve_project_path(str(m10_dir)) if m10_dir else None),
    )
    training = MlopsTraining(
        random_seed=int(training_payload.get("random_seed", 2026121913)),
        champion_fixture_version=str(
            training_payload.get("champion_fixture_version", "fixture-v1")
        ),
        challenger_fixture_version=str(
            training_payload.get("challenger_fixture_version", "fixture-challenger-v1")
        ),
        successor_fixture_version=str(
            training_payload.get("successor_fixture_version", "fixture-champion-v2")
        ),
        dataset_version=str(training_payload.get("dataset_version", "mlops-fixture-v1")),
        retraining_holdout_fraction=float(
            training_payload.get("retraining_holdout_fraction", 0.25)
        ),
    )
    return MlopsConfig(
        profile_version=str(section.get("profile_version", "unknown")),
        promotion=promotion,
        training=training,
        paths=paths,
        write_markdown_report=bool(section.get("write_markdown_report", True)),
        run_m10_candidate_registration=bool(section.get("run_m10_candidate_registration", False)),
    )


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigurationError(f"Config file not found: {path}")
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ConfigurationError("Config root must be a mapping")
    return loaded


def _required_str(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"Missing required config value: {key}")
    return value
