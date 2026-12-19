"""Deterministic experimentation run identifiers."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_experimentation.config import (
    IndustrialExperimentationConfig,
)
from manufacturing_intelligence.industrial_experimentation.definitions import (
    EXPERIMENTATION_FRAMEWORK_VERSION,
)


def experimentation_run_id(
    config: IndustrialExperimentationConfig,
    *,
    assignment_manifest_path: Any,
    input_hashes: dict[str, str],
) -> str:
    assignment_hash = sha256_file(assignment_manifest_path)
    stable: dict[str, Any] = {
        "profile_version": config.profile_version,
        "experimentation_framework_version": EXPERIMENTATION_FRAMEWORK_VERSION,
        "random_seed": config.random_seed,
        "machine_count": config.machine_count,
        "experiment_horizon_operating_hours": config.experiment_horizon_operating_hours,
        "assignment_manifest_sha256": assignment_hash,
        "input_hashes": input_hashes,
    }
    digest = hashlib.sha256(
        json.dumps(stable, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return f"EXP-{digest[:16]}"
