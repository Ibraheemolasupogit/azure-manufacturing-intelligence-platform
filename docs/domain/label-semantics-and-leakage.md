# Label semantics and leakage risks (M04)

Ground truth lives in `ground_truth_labels.jsonl`. Observable telemetry lives in `instrumented_equipment_health.jsonl`. **Do not join labels into operational feature pipelines without temporal guards.**

## Time semantics

| Field | Meaning |
| --- | --- |
| `observation_time` | Timestamp of the sensor reading (UTC ISO-8601 `Z`). |
| `prediction_time` | Point-in-time scoring instant; equals `observation_time` for M04 point labels. |
| `event_time` | Confirmed in-window failure timestamp when the asset fails during simulation; empty when window-censored. |
| `label_available_time` | Earliest time the exported label row may be used for training or evaluation (see below). |

## Outcome classes (M04)

| Concept | M04 representation |
| --- | --- |
| Failure observed by prediction time | `failure_observed_by_prediction_time == true` when `event_time` is set and `prediction_time >= event_time`. |
| Future failure within a prediction horizon | **Not in M04.** Deferred to UPGRADE-M05/M10 (`prediction_time < failure_time <= prediction_time + horizon`). |
| Window-censored / indeterminate at observation | `right_censored == true` (no failure in simulation window). Pre-failure rows on assets that eventually fail are **not** horizon-negative labels. |

## Label fields

- `is_anomalous` — simulated abnormal regime (excludes post-PM recovery).
- `fault_category` / `fault_severity` — scenario ground truth, not operator classifications.
- `failure_observed_by_prediction_time` — historical failure already reached at or before `prediction_time` (renamed from the misleading `failure_occurred_in_horizon` in M04B).
- `time_to_failure_hours` / `remaining_useful_life_hours` — from `prediction_time` to `event_time` when the asset fails in-window; empty when window-censored.
- `right_censored` — asset had no failure through the simulation window end.
- `maintenance_intervention` / `recovery_indicator` — PM or post-failure maintenance state; recovery rows do not inherit failure observations from other operating cycles.

## Label availability and censoring

- **Observed failure** or **TTF/RUL** tied to a known `event_time`: `label_available_time == event_time` (outcome is not legitimate before the failure is known).
- **Window-censored negative** (no in-window failure): `label_available_time == max(observation_time, observation_window_end)` so incomplete follow-up before window end is not a justified negative label.
- **Observed failure** on readings after the failure instant: `label_available_time == event_time` (may precede `observation_time` because the outcome was fixed at failure).
- Asset-level `reliability_observations.jsonl` exposes `right_censored` and `failed_during_window` for survival-style analysis. Exactly one of failure or censoring applies per row.

## Anomaly evaluation maturity (M05A)

`label_available_time` governs **survival, TTF/RUL, and observed-failure fields** — not contemporaneous `is_anomalous` regime labels.

| Concern | Rule |
| --- | --- |
| Feature availability at scoring time | Telemetry only; no label columns in `manufacturing_intelligence.features` |
| Training-time label use (future milestones) | Enforce `label_available_time <= train_cutoff` for survival/outcome fields |
| Retrospective `is_anomalous` evaluation | **Anomaly label maturity:** regime labels mature at `observation_time`; window-censored `is_anomalous == false` negatives mature when `evaluation_cutoff >= observation_window_end` |
| Incorrect rule (M05 pre-M05A) | `label_available_time <= observation_time` for `is_anomalous` conflates survival censoring with regime truth and collapses eligible rows |

M04 `label_available_time` on pre-failure failing assets is set to `event_time` because TTF/RUL fields require the failure instant to be known; that does **not** mean the abnormal **regime** was unknowable at the earlier observation in synthetic evaluation.

## Leakage prevention (M04)

1. Telemetry rows **exclude** future failure times and RUL.
2. Label file **excludes** raw `measurement`, `threshold_status`, and related observable fields.
3. Training pipelines must enforce `label_available_time <= training_cutoff` (enforced in M05+).
4. Using full-window failure labels at early timestamps without censoring- and availability-aware splits would leak — document splits at M10.

## Disclaimer

Synthetic labels support pipeline testing only. They do not demonstrate real-world predictive performance.