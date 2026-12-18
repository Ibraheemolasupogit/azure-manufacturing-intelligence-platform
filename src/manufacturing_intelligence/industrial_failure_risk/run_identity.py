"""Deterministic run identity for failure-risk pipelines."""

from __future__ import annotations

import hashlib
import json

from manufacturing_intelligence.industrial_failure_risk.config import FailureRiskConfig


def failure_risk_run_id(config: FailureRiskConfig, input_hashes: dict[str, str]) -> str:
    payload = {
        "profile_version": config.profile_version,
        "prediction_horizon_hours": config.evaluation.prediction_horizon_hours,
        "decision_threshold": config.models.decision_threshold,
        "random_seed": config.models.random_seed,
        "input_hashes": input_hashes,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
    return f"FRISK-{digest[:16]}"
