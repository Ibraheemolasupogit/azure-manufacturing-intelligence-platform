"""Supervised failure-risk model runners."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]
from sklearn.ensemble import RandomForestClassifier  # type: ignore[import-untyped]
from sklearn.impute import SimpleImputer  # type: ignore[import-untyped]
from sklearn.linear_model import LogisticRegression  # type: ignore[import-untyped]
from sklearn.pipeline import Pipeline  # type: ignore[import-untyped]
from sklearn.preprocessing import StandardScaler  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_failure_risk.definitions import (
    MIN_ROWS_RANDOM_FOREST,
    MIN_TRAIN_NEGATIVES,
    MIN_TRAIN_POSITIVES,
)


@dataclass(frozen=True)
class ModelBundle:
    name: str
    pipeline: Pipeline | None
    status: str
    reason: str | None
    feature_columns: tuple[str, ...]
    hyperparameters: dict[str, Any]

    def predict_proba(self, matrix: np.ndarray) -> np.ndarray | None:
        if self.pipeline is None:
            return None
        probabilities = self.pipeline.predict_proba(matrix)
        if probabilities.shape[1] < 2:
            return np.zeros(len(matrix))
        return np.asarray(probabilities[:, 1], dtype=float)


def fit_logistic_regression(
    features: pd.DataFrame,
    labels: np.ndarray,
    *,
    feature_columns: list[str],
    random_seed: int,
) -> ModelBundle:
    positives = int(np.sum(labels))
    negatives = int(len(labels) - positives)
    params = {"random_state": random_seed, "max_iter": 400, "class_weight": "balanced"}
    if positives < MIN_TRAIN_POSITIVES or negatives < MIN_TRAIN_NEGATIVES:
        return ModelBundle(
            name="logistic_regression",
            pipeline=None,
            status="suppressed",
            reason="insufficient_class_support_in_training",
            feature_columns=tuple(feature_columns),
            hyperparameters=params,
        )
    pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", LogisticRegression(**params)),
        ]
    )
    matrix = features.loc[:, feature_columns].to_numpy(dtype=float)
    pipeline.fit(matrix, labels)
    return ModelBundle(
        name="logistic_regression",
        pipeline=pipeline,
        status="available",
        reason=None,
        feature_columns=tuple(feature_columns),
        hyperparameters=params,
    )


def fit_random_forest(
    features: pd.DataFrame,
    labels: np.ndarray,
    *,
    feature_columns: list[str],
    random_seed: int,
    n_estimators: int,
) -> ModelBundle:
    positives = int(np.sum(labels))
    negatives = int(len(labels) - positives)
    params = {
        "random_state": random_seed,
        "n_estimators": n_estimators,
        "max_depth": 5,
        "min_samples_leaf": 3,
        "class_weight": "balanced_subsample",
    }
    if len(labels) < MIN_ROWS_RANDOM_FOREST:
        return ModelBundle(
            name="random_forest",
            pipeline=None,
            status="suppressed",
            reason="insufficient_training_rows",
            feature_columns=tuple(feature_columns),
            hyperparameters=params,
        )
    if positives < MIN_TRAIN_POSITIVES or negatives < MIN_TRAIN_NEGATIVES:
        return ModelBundle(
            name="random_forest",
            pipeline=None,
            status="suppressed",
            reason="insufficient_class_support_in_training",
            feature_columns=tuple(feature_columns),
            hyperparameters=params,
        )
    pipeline = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("model", RandomForestClassifier(**params)),
        ]
    )
    matrix = features.loc[:, feature_columns].to_numpy(dtype=float)
    pipeline.fit(matrix, labels)
    return ModelBundle(
        name="random_forest",
        pipeline=pipeline,
        status="available",
        reason=None,
        feature_columns=tuple(feature_columns),
        hyperparameters=params,
    )
