# TD-M04-EXPOSURE — Operational exposure double-counting in fault simulation

## Defect summary

In `fault_simulation/engine.py`, `machine_runtime[machine_id] += 8.0` runs **inside the per-sensor loop** (`SENSOR_ORDER`: temperature and vibration). Each instrumented reading therefore adds eight hours twice per reading slot, and accumulation continues after `failed_today` because the sensor loop still executes.

Reported `operational_exposure_hours` in `reliability_observations.jsonl` is the terminal `machine_runtime` value copied in `_build_reliability_observations`.

## Observed impact (CI smoke profile)

| Setting | Value |
| --- | --- |
| Machines | 2 |
| Days | 3 (`2026-01-01`–`2026-01-03`) |
| Readings / machine / day | 3 |
| Sensor types | 2 |

Per machine, naive upper bound from readings: \(3 \times 3 \times 2 \times 8 = 144\) operational hours reported vs **71** calendar hours in the observation window (`observation_start` → `observation_end`). Cohort totals: **288** operational hours vs **142** combined calendar windows (and **73** calendar hours at risk for survival).

Failed assets can show operational exposure **greater than time-at-risk** (e.g. failure at 2 h calendar with 144 h operational exposure) because runtime is not capped at failure.

## Affected consumers

| Consumer | Impact |
| --- | --- |
| `reliability_observations.jsonl` | Authored field is inflated |
| M04 validation summaries | Exposure totals overstate operating time |
| **UPGRADE-M09** `summarize_maintenance_metrics` | Operational incidence suppressed in M09A when unjustified |
| Future rate-based PdM / incidence KPIs | Any denominator using `operational_exposure_hours` without audit |

Kaplan–Meier and calendar-time cohort durations in M09 use `observation_start` / `event_time` / `observation_end` and are **not** affected by this defect.

## M09A mitigation (no M04 code change)

- `audit_operational_exposure` flags per-episode and cohort violations.
- `observed_failure_incidence_per_operational_hour` is **suppressed** when exposure cannot be justified.
- `observed_first_failure_incidence_per_calendar_hour_at_risk` is reported separately (failures ÷ sum of calendar hours at risk).

## Bounded remediation proposal (coordinator approval required)

1. Move runtime accumulation **outside** the sensor loop (once per reading slot or once per production hour), using a single agreed hour increment per slot.
2. Stop incrementing `machine_runtime` after failure (`failed_today`) or after corrective downtime begins.
3. Optionally align increments with `operating_mode` / `service_hours` semantics documented in contracts.
4. Add a fault-simulation unit test: cohort operational exposure ≤ sum of observation windows and ≤ time-at-risk for failed machines.
5. Regenerate **only** `.generated/` profiles; do not bump tracked `data/` without CR-2.

## Status

**Open technical debt** — documented in UPGRADE-M09A; M04 generator untouched pending coordinator approval.