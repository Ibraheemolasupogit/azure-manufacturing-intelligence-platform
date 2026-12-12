"""Inferential statistics with explicit assumptions and limitations."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_eda.definitions import (
    MIN_INFERENTIAL_SAMPLE,
    RECOMMENDED_INFERENTIAL_SAMPLE,
    SHAPIRO_MAX_SAMPLE,
)
from manufacturing_intelligence.industrial_eda.types import (
    AnalysisLimitation,
    ComparisonResult,
    ConfidenceIntervalResult,
)


def mean_confidence_interval(
    values: np.ndarray,
    *,
    confidence_level: float = 0.95,
) -> ConfidenceIntervalResult:
    clean = values[np.isfinite(values)]
    n = int(clean.size)
    limitations: list[AnalysisLimitation] = []
    if n < MIN_INFERENTIAL_SAMPLE:
        limitations.append(
            AnalysisLimitation(
                "insufficient_sample", f"Need at least {MIN_INFERENTIAL_SAMPLE} values."
            )
        )
        return ConfidenceIntervalResult(
            method="student_t_mean",
            point_estimate=None,
            lower=None,
            upper=None,
            confidence_level=confidence_level,
            sample_size=n,
            assumptions=("independent_observations", "approximately_normal_or_large_n"),
            limitations=tuple(limitations),
        )
    mean = float(np.mean(clean))
    sem = stats.sem(clean, nan_policy="omit")
    df = n - 1
    interval = stats.t.interval(confidence_level, df=df, loc=mean, scale=sem)
    if n < RECOMMENDED_INFERENTIAL_SAMPLE:
        limitations.append(
            AnalysisLimitation(
                "small_sample",
                (
                    f"Sample size below recommended {RECOMMENDED_INFERENTIAL_SAMPLE}; "
                    "t-interval may be wide."
                ),
            )
        )
    return ConfidenceIntervalResult(
        method="student_t_mean",
        point_estimate=mean,
        lower=float(interval[0]),
        upper=float(interval[1]),
        confidence_level=confidence_level,
        sample_size=n,
        assumptions=("independent_observations", "approximately_normal_or_large_n"),
        limitations=tuple(limitations),
    )


def assumption_diagnostics(group_a: np.ndarray, group_b: np.ndarray) -> dict[str, Any]:
    checks: dict[str, Any] = {}
    for label, sample in (("group_a", group_a), ("group_b", group_b)):
        clean = sample[np.isfinite(sample)]
        n = int(clean.size)
        normality: dict[str, Any] = {"sample_size": n, "available": False}
        if MIN_INFERENTIAL_SAMPLE <= n <= SHAPIRO_MAX_SAMPLE:
            if np.std(clean) == 0:
                normality.update(
                    {
                        "available": False,
                        "reason": "constant_sample",
                    }
                )
            else:
                stat, p_value = stats.shapiro(clean)
                normality.update(
                    {
                        "available": True,
                        "test": "shapiro_wilk",
                        "statistic": float(stat),
                        "p_value": float(p_value),
                        "approximate_normal": p_value >= 0.05,
                    }
                )
        elif n > SHAPIRO_MAX_SAMPLE:
            normality["reason"] = "sample_too_large_for_shapiro"
        else:
            normality["reason"] = "insufficient_sample"
        checks[f"{label}_normality"] = normality
    clean_a = group_a[np.isfinite(group_a)]
    clean_b = group_b[np.isfinite(group_b)]
    variance: dict[str, Any] = {"available": False}
    if clean_a.size >= MIN_INFERENTIAL_SAMPLE and clean_b.size >= MIN_INFERENTIAL_SAMPLE:
        if np.std(clean_a) == 0 and np.std(clean_b) == 0:
            variance.update({"available": False, "reason": "both_groups_constant"})
        else:
            stat, p_value = stats.levene(clean_a, clean_b, center="median")
            variance.update(
                {
                    "available": True,
                    "test": "levene_median",
                    "statistic": float(stat),
                    "p_value": float(p_value),
                    "equal_variance": p_value >= 0.05,
                }
            )
    else:
        variance["reason"] = "insufficient_sample"
    checks["equal_variance"] = variance
    return checks


def cohens_d(group_a: np.ndarray, group_b: np.ndarray) -> float | None:
    clean_a = group_a[np.isfinite(group_a)]
    clean_b = group_b[np.isfinite(group_b)]
    if clean_a.size < 1 or clean_b.size < 1:
        return None
    if clean_a.size + clean_b.size < 2:
        return None
    pooled = np.concatenate([clean_a, clean_b])
    if np.std(pooled, ddof=1) == 0:
        return None
    mean_diff = float(np.mean(clean_a) - np.mean(clean_b))
    n_a, n_b = clean_a.size, clean_b.size
    pooled_var = (
        ((n_a - 1) * np.var(clean_a, ddof=1) + (n_b - 1) * np.var(clean_b, ddof=1))
        / (n_a + n_b - 2)
        if n_a + n_b > 2
        else np.var(pooled, ddof=1)
    )
    if pooled_var == 0:
        return None
    return mean_diff / float(np.sqrt(pooled_var))


def compare_two_groups(
    group_a: np.ndarray,
    group_b: np.ndarray,
    *,
    group_a_label: str = "A",
    group_b_label: str = "B",
    prefer_parametric: bool = True,
) -> ComparisonResult:
    clean_a = group_a[np.isfinite(group_a)]
    clean_b = group_b[np.isfinite(group_b)]
    n_a, n_b = int(clean_a.size), int(clean_b.size)
    limitations: list[AnalysisLimitation] = []
    if n_a < MIN_INFERENTIAL_SAMPLE or n_b < MIN_INFERENTIAL_SAMPLE:
        limitations.append(
            AnalysisLimitation(
                "insufficient_sample",
                "Both groups need at least "
                f"{MIN_INFERENTIAL_SAMPLE} finite values for comparison tests.",
            )
        )
        return ComparisonResult(
            test_name="unavailable",
            statistic=None,
            p_value=None,
            effect_size_name="cohens_d",
            effect_size=None,
            group_a_label=group_a_label,
            group_b_label=group_b_label,
            group_a_n=n_a,
            group_b_n=n_b,
            assumption_checks=assumption_diagnostics(clean_a, clean_b),
            limitations=tuple(limitations),
        )
    assumptions = assumption_diagnostics(clean_a, clean_b)
    normal_ok = all(
        item.get("approximate_normal") is True
        for key, item in assumptions.items()
        if key.endswith("_normality") and item.get("available")
    )
    equal_var = assumptions.get("equal_variance", {}).get("equal_variance")
    effect = cohens_d(clean_a, clean_b)
    use_parametric = prefer_parametric and normal_ok
    if use_parametric:
        equal = True if equal_var is None else bool(equal_var)
        stat, p_value = stats.ttest_ind(clean_a, clean_b, equal_var=equal)
        test_name = "welch_t" if not equal else "student_t"
    else:
        stat, p_value = stats.mannwhitneyu(clean_a, clean_b, alternative="two-sided")
        test_name = "mann_whitney_u"
        if not normal_ok:
            limitations.append(
                AnalysisLimitation(
                    "nonparametric_fallback",
                    "Nonparametric comparison used due to normality or preference.",
                )
            )
    return ComparisonResult(
        test_name=test_name,
        statistic=float(stat),
        p_value=float(p_value),
        effect_size_name="cohens_d",
        effect_size=effect,
        group_a_label=group_a_label,
        group_b_label=group_b_label,
        group_a_n=n_a,
        group_b_n=n_b,
        assumption_checks=assumptions,
        limitations=tuple(limitations),
    )


def adjust_p_values_bh(p_values: list[float]) -> list[float]:
    """Benjamini-Hochberg FDR-adjusted p-values."""
    m = len(p_values)
    if m == 0:
        return []
    order = np.argsort(p_values)
    adjusted = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        index = order[rank]
        raw = p_values[index]
        value = min(prev, raw * m / (rank + 1))
        adjusted[index] = value
        prev = value
    return [float(item) for item in adjusted]


def adjust_p_values_bonferroni(p_values: list[float]) -> list[float]:
    m = len(p_values)
    return [min(1.0, float(p) * m) for p in p_values]


def multiple_testing_summary(
    hypothesis_ids: list[str],
    p_values: list[float],
    *,
    method: str = "benjamini_hochberg",
    alpha: float = 0.05,
) -> dict[str, Any]:
    if len(hypothesis_ids) != len(p_values):
        raise ValueError("hypothesis_ids and p_values length mismatch")
    if method == "benjamini_hochberg":
        adjusted = adjust_p_values_bh(p_values)
    elif method == "bonferroni":
        adjusted = adjust_p_values_bonferroni(p_values)
    else:
        raise ValueError(f"Unknown adjustment method: {method}")
    rows = []
    for hid, raw, adj in zip(hypothesis_ids, p_values, adjusted, strict=True):
        rows.append(
            {
                "hypothesis_id": hid,
                "raw_p_value": raw,
                "adjusted_p_value": adj,
                "significant_at_alpha": adj < alpha,
            }
        )
    return {"method": method, "alpha": alpha, "tests": rows}
