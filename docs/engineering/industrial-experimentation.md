# Industrial experimentation and causal inference (UPGRADE-M12)

Governed local-first workflow for **prespecified synthetic RCTs** and a **labelled observational causal demo**. Does not execute maintenance actions or claim factory-valid causal proof.

## Industrial question

Does a revised preventive-maintenance policy reduce unplanned downtime without disproportionate maintenance spend?

## Experimental unit

- **Primary unit:** `machine_id` (independent machine trajectories).
- **Cluster mode:** when `machines_per_cluster > 1`, randomization occurs at `cluster_id` (line) to avoid partial interference within a line.

Hourly sensor readings are **not** experimental units.

## Counterfactual data

Historical **M04** fault outputs are **observational** (pre-assigned trajectories). M12 uses a versioned **maintenance-policy simulator** under `.generated/` without modifying the M04 generator.

**TD-M04-EXPOSURE:** do not use `operational_exposure_hours` as a trusted runtime denominator.

## Pipeline

```text
configs/industrial_experimentation_*.yaml
  → assignment_manifest.json
  → machine_outcomes.jsonl (simulator)
  → rct_analysis.json + observational_causal.json
  → report + manifest
  → validate-existing-run
```

## Make targets

```bash
make industrial-experimentation-ci
make validate-industrial-experimentation-ci
make industrial-experimentation-eval-local   # optional M04 read-only validity file
```

## Estimands

| Analysis | Estimand |
| --- | --- |
| RCT | ITT mean difference in unplanned downtime hours per machine over horizon |
| Observational demo | Wear-adjusted associational ATE on synthetic confounded cohort (limitations explicit) |

## Integrity tests

See `tests/unit/test_m12_industrial_experimentation.py` (randomisation, leakage, cluster integrity, suppression, manifest tampering).