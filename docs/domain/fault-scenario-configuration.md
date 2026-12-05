# Fault scenario configuration

Profiles live under `configs/synthetic_fault_ci.yaml` and `configs/synthetic_fault_local.yaml`.

## Top-level sections

| Section | Purpose |
| --- | --- |
| `fault_simulation` | Profile version, seed, date range, `generation_mode` |
| `entities` | Plant/line/machine catalog sizing (reuses M2 entity block) |
| `volumes.readings_per_machine_day` | Telemetry cadence per machine |
| `scenarios.trajectory_weights` | Normalised mixture over `TRAJECTORY_KEYS` |
| `scenarios.assignment_strategy` | `weighted_random` (default) or `round_robin` (acceptance / coverage tests) |
| `scenarios.intermittent_spike_probability` | Spike rate for intermittent trajectory |
| `scenarios.gradual_failure_day_fraction_*` | Failure timing window as fraction of observation days |
| `thresholds.vibration` / `thresholds.temperature` | Baseline, warning, critical, unit |

## Generation modes

- `fault_ci_smoke` — lightweight CI (`make generate-fault-ci`).
- `fault_local_extended` — larger local evaluation (`make generate-fault-local`).

## Determinism

- `random_seed` drives `random.Random` for trajectories and noise.
- `run_id` is a hash of profile version, schema version, seed, dates, and mode.
- Re-running with the same profile and seed yields byte-identical dataset files.

## Validation

Invalid weights, threshold ordering, or disallowed output paths raise `ConfigurationError` before writes.