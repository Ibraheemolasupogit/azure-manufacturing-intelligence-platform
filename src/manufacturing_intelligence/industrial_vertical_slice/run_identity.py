"""Deterministic vertical slice run identifiers."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from manufacturing_intelligence.industrial_vertical_slice.config import VerticalSliceConfig
from manufacturing_intelligence.industrial_vertical_slice.definitions import (
    EVIDENCE_CONTRACT_VERSION,
    VERTICAL_SLICE_FRAMEWORK_VERSION,
)


def vertical_slice_run_id(
    config: VerticalSliceConfig,
    upstream_fingerprints: dict[str, str],
) -> str:
    stable: dict[str, Any] = {
        "profile_version": config.profile_version,
        "framework_version": VERTICAL_SLICE_FRAMEWORK_VERSION,
        "evidence_contract_version": EVIDENCE_CONTRACT_VERSION,
        "upstream_fingerprints": upstream_fingerprints,
        "prediction_horizon_hours": config.prediction_horizon_hours,
    }
    digest = hashlib.sha256(
        json.dumps(stable, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return f"IVS-{digest[:16]}"
