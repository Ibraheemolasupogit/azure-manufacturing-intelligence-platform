# TD-1 — Isolation Forest in-sample scoring

| Field | Value |
| --- | --- |
| ID | TD-1 |
| Status | **Remediated (operational path)** — legacy batch diagnostic preserved |
| UPGRADE | M05 |

## Context

Milestones 6–7 implemented Isolation Forest by fitting and scoring on the **same** chronological group (`fit` + `decision_function` on all rows). That enables retrospective diagnostics but leaks future pattern structure into earlier scores (TD-1).

## Decision

1. **Preserve** historical maintenance and quality pipelines and portfolio evidence (`retrospective_batch_diagnostic` status unchanged).
2. **Introduce** leakage-safe operational Isolation Forest in `manufacturing_intelligence.industrial_anomaly` with train / calibration / evaluation partitions.
3. **Expose** optional `batch_diagnostic` scores alongside operational scores in M05 evaluation outputs for explicit comparison.

## Consequences

- Portfolio README counts for maintenance/quality anomalies remain valid.
- Enterprise claims for **operational** anomaly detection must cite M05 operational regimes and evaluation reports, not batch diagnostics alone.
- Future refactors may delegate maintenance batch IF to `score_batch_diagnostic_isolation_forest` without changing semantics.

## Operational consumers (M05A)

| Output | Regime column | Safe for operational narrative |
| --- | --- | --- |
| Maintenance / quality `anomaly_scores.csv` | `isolation_forest_status == retrospective_batch_diagnostic` | **No** (diagnostic only) |
| M05 `operational_anomaly_scores.jsonl` | `scoring_regime == operational` | **Yes** (with synthetic limitations) |
| M05 `batch_diagnostic_if_*` columns | `batch_diagnostic` | **No** |
| Combined detector | `combined_operational_flag` | **Yes** — excludes batch diagnostic by construction |