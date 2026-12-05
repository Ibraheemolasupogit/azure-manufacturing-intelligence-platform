# Industrial anomaly evaluation (UPGRADE-M05)

Leakage-safe operational baselines and bounded evaluation on M04 synthetic telemetry.

## Scoring regimes

| Regime | `scoring_regime` / status | Use |
| --- | --- | --- |
| **Operational** | `operational`, `operational_scored` | Train on chronological train partition; calibrate thresholds on calibration partition; score evaluation partition only |
| **Batch diagnostic** | `batch_diagnostic` | Retrospective in-sample Isolation Forest (TD-1 legacy semantics); **not** operational prediction |

Historical Milestones 6–7 maintenance/quality pipelines preserve `retrospective_batch_diagnostic` Isolation Forest without behavioural change.

## Methods

1. **Robust z-score (operational):** expanding median/MAD within asset grain; threshold calibrated on calibration partition.
2. **Isolation Forest (operational):** `sklearn.ensemble.IsolationForest` with fixed `random_state` and `n_estimators`; fit on train partition per asset grain; score threshold from calibration partition.
3. **Batch diagnostic IF (optional):** fit and score on evaluation slice for comparison only.

## Data boundaries

- Observable telemetry and labels are loaded from separate JSONL files.
- **Scores are computed before any label join** (frozen predictions).
- **Anomaly metrics (M05A):** `anomaly_label_matured` at `evaluation_cutoff` — not raw `label_available_time <= observation_time` (survival/censoring field only).
- See `docs/domain/label-semantics-and-leakage.md` (Anomaly evaluation maturity).
- `failure_observed_by_prediction_time` is **not** used as a prediction target.
- Ground-truth field for anomaly evaluation: `is_anomalous`.

## Outputs (under `.generated/`)

- `operational_anomaly_scores.jsonl`
- `anomaly_evaluation_report.json`
- `anomaly_evaluation_manifest.json`
- `feature_definitions.json`

## Commands

```bash
make generate-fault-ci          # prerequisite telemetry
make anomaly-evaluation-ci
make validate-anomaly-evaluation-ci
```

Local extended profile:

```bash
make generate-fault-anomaly-eval
# configure paths in configs/anomaly_evaluation_local.yaml
```