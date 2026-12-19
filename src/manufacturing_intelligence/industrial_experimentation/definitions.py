"""Versioned definitions for industrial experimentation."""

from __future__ import annotations

EXPERIMENTATION_FRAMEWORK_VERSION = "1.0.0"

EXPERIMENTAL_UNIT_MACHINE = "machine_id"
TREATMENT_CONTROL = "baseline_pm_policy"
TREATMENT_INTERVENTION = "revised_pm_policy"

PRIMARY_ESTIMAND_RCT = (
    "intent_to_treat_mean_difference_unplanned_downtime_hours_per_machine_over_horizon"
)

DISCLAIMER_SYNTHETIC_SIMULATOR = (
    "Outcomes originate from a versioned local maintenance-policy simulator under "
    ".generated/; they do not prove shop-floor causal effects."
)
DISCLAIMER_M04_OBSERVATIONAL = (
    "Historical M04 fault trajectories are observational and do not support "
    "counterfactual maintenance policy assignment."
)
DISCLAIMER_NO_PRODUCTION_CAUSAL = (
    "No automatic maintenance actions, production ROI claims, or real factory intervention proof."
)

MIN_MACHINES_PER_ARM = 3
RECOMMENDED_MACHINES_PER_ARM = 8
