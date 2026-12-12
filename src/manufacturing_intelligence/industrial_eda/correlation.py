"""Correlation analysis with sample-size disclosure."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]
from scipy import stats  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_eda.definitions import MIN_INFERENTIAL_SAMPLE
from manufacturing_intelligence.industrial_eda.sampling_units import MIN_INDEPENDENT_UNITS


def pearson_spearman_pair(
    x: np.ndarray,
    y: np.ndarray,
    *,
    x_name: str,
    y_name: str,
) -> dict[str, Any]:
    mask = np.isfinite(x) & np.isfinite(y)
    xs = x[mask]
    ys = y[mask]
    n = int(xs.size)
    result: dict[str, Any] = {
        "x_name": x_name,
        "y_name": y_name,
        "pairwise_n": n,
        "pearson": None,
        "spearman": None,
        "limitations": [],
    }
    if n < MIN_INFERENTIAL_SAMPLE:
        result["limitations"].append(
            {
                "code": "insufficient_pairs",
                "message": f"Need at least {MIN_INFERENTIAL_SAMPLE} paired finite values.",
            }
        )
        return result
    if np.std(xs) == 0 or np.std(ys) == 0:
        result["limitations"].append(
            {"code": "zero_variance", "message": "Correlation undefined for constant input."}
        )
        return result
    pearson_r, pearson_p = stats.pearsonr(xs, ys)
    spearman_r, spearman_p = stats.spearmanr(xs, ys)
    result["pearson"] = {"r": float(pearson_r), "p_value": float(pearson_p)}
    result["spearman"] = {"rho": float(spearman_r), "p_value": float(spearman_p)}
    return result


def pearson_spearman_pair_independent_units(
    x: np.ndarray,
    y: np.ndarray,
    *,
    independent_unit_count: int,
    observation_count: int | None = None,
    x_name: str,
    y_name: str,
) -> dict[str, Any]:
    """Correlation with explicit unit accounting; suppress p-values when unjustified."""
    mask = np.isfinite(x) & np.isfinite(y)
    xs = x[mask]
    ys = y[mask]
    obs_count = int(observation_count if observation_count is not None else xs.size)
    result: dict[str, Any] = {
        "x_name": x_name,
        "y_name": y_name,
        "pairwise_n": int(xs.size),
        "observation_count": obs_count,
        "independent_unit_count": independent_unit_count,
        "pearson": None,
        "spearman": None,
        "limitations": [],
    }
    suppress = False
    reasons: list[str] = []
    if obs_count > independent_unit_count > 0:
        suppress = True
        reasons.append("pseudoreplication_repeated_observations_per_unit")
    if independent_unit_count < MIN_INDEPENDENT_UNITS:
        suppress = True
        reasons.append("insufficient_independent_units")
    if xs.size < MIN_INFERENTIAL_SAMPLE:
        result["limitations"].append(
            {
                "code": "insufficient_pairs",
                "message": f"Need at least {MIN_INFERENTIAL_SAMPLE} paired finite values.",
            }
        )
        return result
    if np.std(xs) == 0 or np.std(ys) == 0:
        result["limitations"].append(
            {"code": "zero_variance", "message": "Correlation undefined for constant input."}
        )
        return result
    pearson_r, pearson_p = stats.pearsonr(xs, ys)
    spearman_r, spearman_p = stats.spearmanr(xs, ys)
    pearson_payload: dict[str, Any] = {"r": float(pearson_r)}
    spearman_payload: dict[str, Any] = {"rho": float(spearman_r)}
    if suppress:
        pearson_payload["p_value"] = None
        spearman_payload["p_value"] = None
        pearson_payload["inferential_status"] = "suppressed"
        spearman_payload["inferential_status"] = "suppressed"
        for code in reasons:
            result["limitations"].append(
                {
                    "code": code,
                    "message": "Inferential correlation suppressed; see unit metadata.",
                }
            )
    else:
        pearson_payload["p_value"] = float(pearson_p)
        spearman_payload["p_value"] = float(spearman_p)
    result["pearson"] = pearson_payload
    result["spearman"] = spearman_payload
    return result


def correlation_matrix(
    frame: pd.DataFrame,
    columns: list[str],
) -> list[dict[str, Any]]:
    available = [column for column in columns if column in frame.columns]
    pairs: list[dict[str, Any]] = []
    for index, left in enumerate(available):
        for right in available[index + 1 :]:
            pairs.append(
                pearson_spearman_pair(
                    frame[left].to_numpy(dtype=float),
                    frame[right].to_numpy(dtype=float),
                    x_name=left,
                    y_name=right,
                )
            )
    return pairs


def correlation_matrix_independent_units(
    frame: pd.DataFrame,
    columns: list[str],
    *,
    independent_unit_count: int,
    observation_count: int | None = None,
) -> list[dict[str, Any]]:
    available = [column for column in columns if column in frame.columns]
    obs_count = observation_count if observation_count is not None else len(frame)
    pairs: list[dict[str, Any]] = []
    for index, left in enumerate(available):
        for right in available[index + 1 :]:
            pairs.append(
                pearson_spearman_pair_independent_units(
                    frame[left].to_numpy(dtype=float),
                    frame[right].to_numpy(dtype=float),
                    independent_unit_count=independent_unit_count,
                    observation_count=obs_count,
                    x_name=left,
                    y_name=right,
                )
            )
    return pairs
