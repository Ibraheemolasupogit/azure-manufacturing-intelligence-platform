"""Deterministic reliability run identifiers."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from manufacturing_intelligence.industrial_reliability.config import IndustrialReliabilityConfig
from manufacturing_intelligence.industrial_reliability.definitions import (
    RELIABILITY_FRAMEWORK_VERSION,
)


def reliability_run_id(config: IndustrialReliabilityConfig, input_hashes: dict[str, str]) -> str:
    stable: dict[str, Any] = {
        "profile_version": config.profile_version,
        "reliability_framework_version": RELIABILITY_FRAMEWORK_VERSION,
        "confidence_level": config.confidence_level,
        "rmst_horizon_hours": config.rmst_horizon_hours,
        "survival_horizons_hours": list(config.survival_horizons_hours),
        "rul_landmark_hours": config.rul_landmark_hours,
        "rul_remaining_horizon_hours": config.rul_remaining_horizon_hours,
        "input_hashes": input_hashes,
    }
    digest = hashlib.sha256(
        json.dumps(stable, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return f"REL-{digest[:16]}"
