"""Deterministic run identifiers for MLOps lifecycle demonstrations."""

from __future__ import annotations

import hashlib
import json
from typing import Any

MLOPS_RUN_PREFIX = "MLOPS"


def mlops_run_id(seed_material: dict[str, Any]) -> str:
    payload = json.dumps(seed_material, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    return f"{MLOPS_RUN_PREFIX}-{digest}"
