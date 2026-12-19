# TD-M12 — Causal identification for maintenance-policy experiments

## Context

UPGRADE-M12 asks whether a revised PM policy reduces unplanned downtime without disproportionate cost. Real plants require either randomised rollout or strong observational identification; this repository stays **synthetic and local-first**.

## Decision

| Source | Use for causal effect? | Rationale |
| --- | --- | --- |
| M04 fault/maintenance JSONL | **No** | Trajectories are pre-scripted; no assignable policy knob |
| M12 policy simulator (`.generated/`) | **RCT demo only** | Explicit counterfactual parameters + random assignment |
| M12 observational cohort | **Adjusted demo only** | Wear confounding by construction; residual confounding acknowledged |

## RCT identification assumptions (synthetic)

- Independent machines conditional on simulator parameters.
- Random assignment at machine or cluster grain.
- No interference between machines (local simulator).
- ITT with documented non-adherence in intervention arm.

## Observational identification (synthetic)

- DAG: `wear_index → high_intensity_pm` and `wear_index → downtime`; adjust `wear_index`.
- Positivity checked on wear strata.
- Sensitivity: Rosenbaum Γ qualitative grid.
- **Not** claimed as production ATE.

## Consequences

- Manifests set `production_causal_claim: false`.
- GenAI guardrails continue to block unsupported causal proof.
- M49 business-value milestones must not cite M12 as ROI evidence for real plants.

## Status

**Accepted** for UPGRADE-M12 local capability demonstration.