# Vertical slice evidence — Release 1

## Integrated flow

```text
synthetic_fault_generation (M04 CI)
  → industrial_anomaly operational scores (M05)
  → manufacturing_kpi machine context (M07, portfolio production events)
  → industrial_failure_risk prospective artefact (M10)
  → industrial_vertical_slice catalogue + diagnosis + proposal (M11)
  → optional human_review_ledger (local_gate_v1)
```

## CI demonstration lineage

| Stage | Run identity | Path |
| --- | --- | --- |
| Fault generation | manifest `run_id` in `.generated/ci/fault/raw/fault_generation_manifest.json` | Telemetry: `instrumented_equipment_health.jsonl` |
| Anomaly | `anomaly_evaluation_manifest.json` → `run_id` | `operational_anomaly_scores.jsonl` |
| KPI | `manufacturing_kpi_manifest.json` → `run_id` | `machine_kpi_records.jsonl` |
| Failure risk | `failure_risk_manifest.json` → analytical `run_id` | `predictions/failure_risk_predictions.jsonl` (may be empty in CI) |
| Vertical slice | `industrial_vertical_slice_manifest.json` → `run_id` | `.generated/ci/industrial_vertical_slice/` |

## Alignment assumptions (CI profile)

- Anchor machine/time chosen deterministically from **operational** anomaly scores in the M05 evaluation window (prefers `combined_operational_flag=true`).
- CI fault assets (`MACH-01-01-01`, `MACH-01-01-02`) may not overlap machines present in portfolio `production_events.jsonl`; KPI context can be **missing** for the anchor machine — recorded in `alignment_report.json` and diagnosis `missing_evidence`.
- KPI when present is a **reporting-window aggregate** (`2026-01-portfolio-shift-1`), not point-in-time plant measurement.
- M10 CI profile often has **zero** evaluation-eligible rows; failure-risk prediction evidence is explicitly marked `missing` rather than fabricated.

## Release 1 local demonstration (UPGRADE-M11A)

| Stage | Path under `.generated/` |
| --- | --- |
| M10A fault + FR eval | `failure_risk_m10a/`, `failure_risk_m10a_eval/` |
| Production events prep | `release1_demo/production_events.jsonl` |
| KPI / anomaly | `release1_demo/manufacturing_kpi/`, `release1_demo/anomaly/` |
| Integrated slice | `release1_demo/industrial_vertical_slice/` |

```bash
make industrial-vertical-slice-release1-local
```

Uses M10A telemetry identities, KPI window clipped to decision time, populated failure-risk predictions, simulated reviewer ledger. CI profile remains lightweight partial evidence — see `upgrade-m11a-evidence.md`.

## Validation

```bash
make validate-industrial-vertical-slice-ci
pytest tests/unit/test_m11_vertical_slice.py tests/unit/test_m11a_release1_assurance.py
```