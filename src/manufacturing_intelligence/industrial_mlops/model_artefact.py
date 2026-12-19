"""JSON-only model artefacts — no arbitrary pickle deserialisation."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_mlops.definitions import (
    FEATURE_SCHEMA_VERSION,
    MODEL_ARTEFACT_FORMAT,
)

_MAX_ABS_WEIGHT = 1_000.0


@dataclass(frozen=True)
class LinearScoringModel:
    model_version: str
    feature_schema_version: str
    feature_names: tuple[str, ...]
    weights: tuple[float, ...]
    bias: float
    decision_threshold: float

    def predict_proba(self, features: dict[str, float]) -> float:
        vector = [_require_feature(features, name) for name in self.feature_names]
        logit = self.bias + sum(w * x for w, x in zip(self.weights, vector, strict=True))
        return _sigmoid(logit)

    def predict_alert(self, features: dict[str, float]) -> bool:
        return self.predict_proba(features) >= self.decision_threshold


def _sigmoid(value: float) -> float:
    if value >= 0:
        exp_neg = math.exp(-value)
        return 1.0 / (1.0 + exp_neg)
    exp_pos = math.exp(value)
    return exp_pos / (1.0 + exp_pos)


def _require_feature(features: dict[str, float], name: str) -> float:
    if name not in features:
        raise DataContractError(f"Missing required feature: {name}")
    return float(features[name])


def export_linear_model(model: LinearScoringModel, path: Path) -> None:
    if len(model.weights) != len(model.feature_names):
        raise DataContractError("Weight and feature name length mismatch")
    for weight in model.weights:
        if abs(weight) > _MAX_ABS_WEIGHT:
            raise DataContractError("Refusing to export out-of-range weight")
    payload: dict[str, Any] = {
        "artefact_format": MODEL_ARTEFACT_FORMAT,
        "model_version": model.model_version,
        "feature_schema_version": model.feature_schema_version,
        "feature_names": list(model.feature_names),
        "weights": list(model.weights),
        "bias": model.bias,
        "decision_threshold": model.decision_threshold,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def load_trusted_linear_model(
    path: Path,
    *,
    expected_sha256: str | None = None,
) -> LinearScoringModel:
    resolved = path.resolve()
    if not resolved.is_file():
        raise DataContractError(f"Model artefact missing: {resolved}")
    if expected_sha256 is not None and sha256_file(resolved) != expected_sha256:
        raise DataContractError(f"Model artefact checksum mismatch: {resolved}")
    payload = json.loads(resolved.read_text(encoding="utf-8"))
    if payload.get("artefact_format") != MODEL_ARTEFACT_FORMAT:
        raise DataContractError("Unsupported model artefact format (pickle not permitted)")
    weights_raw = payload.get("weights")
    names_raw = payload.get("feature_names")
    if not isinstance(weights_raw, list) or not isinstance(names_raw, list):
        raise DataContractError("Invalid linear model payload")
    weights = tuple(float(w) for w in weights_raw)
    names = tuple(str(n) for n in names_raw)
    for weight in weights:
        if abs(weight) > _MAX_ABS_WEIGHT:
            raise DataContractError("Untrusted weight magnitude in artefact")
    return LinearScoringModel(
        model_version=str(payload.get("model_version", "unknown")),
        feature_schema_version=str(payload.get("feature_schema_version", FEATURE_SCHEMA_VERSION)),
        weights=weights,
        feature_names=names,
        bias=float(payload.get("bias", 0.0)),
        decision_threshold=float(payload.get("decision_threshold", 0.5)),
    )


def train_fixture_linear_model(
    feature_matrix: np.ndarray,
    labels: np.ndarray,
    feature_names: tuple[str, ...],
    *,
    model_version: str,
    random_seed: int,
    decision_threshold: float = 0.5,
) -> LinearScoringModel:
    if feature_matrix.shape[1] != len(feature_names):
        raise DataContractError("Feature matrix width mismatch")
    if len(labels) < 4:
        raise DataContractError("Insufficient training rows for fixture model")
    rng = np.random.default_rng(random_seed)
    augmented = np.column_stack([feature_matrix, np.ones(len(labels))])
    try:
        coeffs, _, _, _ = np.linalg.lstsq(augmented, labels.astype(float), rcond=None)
    except np.linalg.LinAlgError as exc:
        raise DataContractError("Fixture training failed") from exc
    weights = tuple(float(c) for c in coeffs[:-1])
    bias = float(coeffs[-1]) + float(rng.normal(0, 0.01))
    return LinearScoringModel(
        model_version=model_version,
        feature_schema_version=FEATURE_SCHEMA_VERSION,
        feature_names=feature_names,
        weights=weights,
        bias=bias,
        decision_threshold=decision_threshold,
    )
