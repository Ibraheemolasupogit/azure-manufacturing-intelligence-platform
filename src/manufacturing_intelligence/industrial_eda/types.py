"""Typed result structures for industrial EDA."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class AnalysisLimitation:
    code: str
    message: str


@dataclass(frozen=True)
class NumericSummary:
    count: int
    missing_count: int
    mean: float | None
    median: float | None
    variance: float | None
    std_dev: float | None
    iqr: float | None
    mad: float | None
    min_value: float | None
    max_value: float | None
    q25: float | None
    q75: float | None
    limitations: tuple[AnalysisLimitation, ...] = ()

    def to_mapping(self) -> dict[str, Any]:
        return {
            "count": self.count,
            "missing_count": self.missing_count,
            "mean": self.mean,
            "median": self.median,
            "variance": self.variance,
            "std_dev": self.std_dev,
            "iqr": self.iqr,
            "mad": self.mad,
            "min_value": self.min_value,
            "max_value": self.max_value,
            "q25": self.q25,
            "q75": self.q75,
            "limitations": [
                {"code": item.code, "message": item.message} for item in self.limitations
            ],
        }


@dataclass(frozen=True)
class ConfidenceIntervalResult:
    method: str
    point_estimate: float | None
    lower: float | None
    upper: float | None
    confidence_level: float
    sample_size: int
    assumptions: tuple[str, ...]
    limitations: tuple[AnalysisLimitation, ...] = ()

    def to_mapping(self) -> dict[str, Any]:
        return {
            "method": self.method,
            "point_estimate": self.point_estimate,
            "lower": self.lower,
            "upper": self.upper,
            "confidence_level": self.confidence_level,
            "sample_size": self.sample_size,
            "assumptions": list(self.assumptions),
            "limitations": [
                {"code": item.code, "message": item.message} for item in self.limitations
            ],
        }


@dataclass(frozen=True)
class ComparisonResult:
    test_name: str
    statistic: float | None
    p_value: float | None
    effect_size_name: str | None
    effect_size: float | None
    group_a_label: str
    group_b_label: str
    group_a_n: int
    group_b_n: int
    assumption_checks: dict[str, Any]
    limitations: tuple[AnalysisLimitation, ...] = ()
    practical_note: str = (
        "Statistical significance does not imply practical manufacturing significance."
    )

    def to_mapping(self) -> dict[str, Any]:
        return {
            "test_name": self.test_name,
            "statistic": self.statistic,
            "p_value": self.p_value,
            "effect_size_name": self.effect_size_name,
            "effect_size": self.effect_size,
            "group_a_label": self.group_a_label,
            "group_b_label": self.group_b_label,
            "group_a_n": self.group_a_n,
            "group_b_n": self.group_b_n,
            "assumption_checks": self.assumption_checks,
            "limitations": [
                {"code": item.code, "message": item.message} for item in self.limitations
            ],
            "practical_note": self.practical_note,
        }


@dataclass
class StudyResult:
    study_id: str
    title: str
    evidence_class: str
    descriptive: dict[str, Any] = field(default_factory=dict)
    inferential: dict[str, Any] = field(default_factory=dict)
    unavailable_analyses: list[dict[str, str]] = field(default_factory=list)
    provenance: dict[str, Any] = field(default_factory=dict)
    limitations: list[dict[str, str]] = field(default_factory=list)

    def to_mapping(self) -> dict[str, Any]:
        return {
            "study_id": self.study_id,
            "title": self.title,
            "evidence_class": self.evidence_class,
            "descriptive": self.descriptive,
            "inferential": self.inferential,
            "unavailable_analyses": self.unavailable_analyses,
            "provenance": self.provenance,
            "limitations": self.limitations,
        }
