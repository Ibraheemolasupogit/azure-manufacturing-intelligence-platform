"""Deterministic KPI run identifiers."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from manufacturing_intelligence.manufacturing_kpi.config import ManufacturingKpiConfig
from manufacturing_intelligence.manufacturing_kpi.definitions import KPI_DEFINITION_VERSION


def kpi_run_id(config: ManufacturingKpiConfig, input_hashes: dict[str, str]) -> str:
    window_payload = [
        {"window_id": window.window_id, "start": window.start_utc, "end": window.end_utc}
        for window in config.reporting_windows
    ]
    stable: dict[str, Any] = {
        "profile_version": config.profile_version,
        "kpi_definition_version": KPI_DEFINITION_VERSION,
        "generate_synthetic_time_evidence": config.generate_synthetic_time_evidence,
        "input_hashes": input_hashes,
        "reporting_windows": window_payload,
    }
    digest = hashlib.sha256(
        json.dumps(stable, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return f"KPI-{digest[:16]}"
