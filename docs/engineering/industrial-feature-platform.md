# Industrial feature platform (UPGRADE-M05)

Shared, leakage-safe feature engineering for governed M04 telemetry (`instrumented_equipment_health.jsonl`).

## Grain and time contract

- **Asset grain (default):** `machine_id + sensor_type + measurement_unit`
- **Observation time:** `timestamp` / `observation_time` (UTC)
- **Value:** `measurement` normalised to `observation_value`
- Features at time *t* use only observations with the same asset grain and timestamp **≤ t** (strictly prior rows for rolling statistics).

## Feature families

| Family | Columns | Causal rule |
| --- | --- | --- |
| Lags | `lag_{n}_observation` | Prior *n* non-missing values in grain |
| Rolling | `rolling_mean_*`, `rolling_std_*`, `rolling_median_*` | Trailing window over prior values only |
| Dynamics | `rate_of_change_1`, `baseline_deviation_median` | Prior history only |
| Observable context | `threshold_span_position`, `runtime_hours`, `service_hours_since_maintenance`, `degradation_index` | Point-in-time telemetry fields |
| Quality | `observation_missing_flag`, `duplicate_timestamp_flag`, `feature_warmup_flag`, `sufficient_history_flag` | Explicit handling policies |

## Policies

- **Duplicates:** `keep_last` per grain + timestamp (configurable).
- **Missing measurements:** flagged; excluded from rolling history accumulation.
- **Warm-up:** `minimum_warmup_observations` before `sufficient_history_flag` is true.
- **Ground truth:** label columns are blocked from model features (`features.guards`).

## Module

`manufacturing_intelligence.features.industrial.build_industrial_features`