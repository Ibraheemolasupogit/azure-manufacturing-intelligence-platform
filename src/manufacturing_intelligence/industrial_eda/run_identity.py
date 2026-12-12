"""Deterministic EDA run identifiers."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from manufacturing_intelligence.industrial_eda.config import IndustrialEdaConfig
from manufacturing_intelligence.industrial_eda.definitions import EDA_FRAMEWORK_VERSION


def eda_run_id(config: IndustrialEdaConfig, input_hashes: dict[str, str]) -> str:
    stable: dict[str, Any] = {
        "profile_version": config.profile_version,
        "eda_framework_version": EDA_FRAMEWORK_VERSION,
        "random_seed": config.random_seed,
        "confidence_level": config.confidence_level,
        "input_hashes": input_hashes,
    }
    digest = hashlib.sha256(
        json.dumps(stable, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return f"EDA-{digest[:16]}"
