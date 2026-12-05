# Synthetic fault simulation (UPGRADE-M04)

Engineering-inspired, deterministic fault injection extending the Milestone 2 `data_generation` catalog and UPGRADE-M03 logical contracts. **Not** a validated physics or FEM model.

## Architecture

- **Catalog:** `data_generation.catalog.build_catalog` (same machine IDs as portfolio ingestion).
- **Engine:** `manufacturing_intelligence.data_generation.fault_simulation.engine`.
- **Outputs:** JSONL datasets + `fault_generation_manifest.json` under `.generated/` only (CR-2).

## Scenario trajectories

| Trajectory | Simulated behaviour | Primary sensors |
| --- | --- | --- |
| `normal_censored` | Stable operation; no failure in window | vibration, temperature |
| `gradual_degradation` | Latent health ramp → fault → optional failure | both |
| `abrupt_failure` | Low noise then sharp excursion + failure | both |
| `overheating` | Temperature-weighted deviation | temperature |
| `abnormal_vibration` | Vibration-weighted deviation | vibration |
| `sensor_drift` | Offset on one sensor type | vibration or temperature |
| `intermittent_fault` | Random spikes; may or may not fail | both |
| `preventive_maintenance` | Mid-window PM, recovery window | both |

Portfolio committed telemetry uses **vibration (`mm_s`)** and **temperature (`celsius`)** only. Pressure and RPM appear in Factory mapping docs but are **not** injected into portfolio instrumented telemetry without schema versioning.

## Entities materialised

| Dataset | Domain contract |
| --- | --- |
| `fault_observations.jsonl` | `FaultObservation` + `fault_category` extension field |
| `failure_events.jsonl` | `FailureEvent` |
| `maintenance_events.jsonl` | `MaintenanceEvent` |
| `reliability_observations.jsonl` | `ReliabilityObservation` |
| `ground_truth_labels.jsonl` | Label semantics (see `label-semantics-and-leakage.md`) |
| `instrumented_equipment_health.jsonl` | `TelemetryReading`-compatible observable grain |

## Commands

```bash
make generate-fault-ci      # .generated/ci/fault/raw
make generate-fault-local   # .generated/fault/raw (extended)
make validate-fault-generation
```

## Integration boundary

Historical ingestion (`configs/ingestion.yaml`) continues to validate **tracked** `data/raw/`. Fault scenarios are consumed by future milestones (M05 features, M09 reliability, M10 labels) via optional configs pointing at `.generated/fault/raw/`.