"""M04 counterfactual validity checks (read-only)."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def inspect_m04_intervention_validity(reliability_path: Path | None) -> dict[str, Any]:
    exists = reliability_path.is_file() if reliability_path else False
    return {
        "m04_supports_randomized_maintenance_intervention": False,
        "reliability_observations_readable": exists,
        "td_m04_exposure": "operational_exposure_hours not used as trusted runtime denominator",
        "reason": (
            "M04 fault simulation emits observational trajectories; treatment arms are not "
            "independently assignable for maintenance-policy RCTs."
        ),
        "counterfactual_fixture": "m12_maintenance_policy_counterfactual_v1 under .generated/",
    }
