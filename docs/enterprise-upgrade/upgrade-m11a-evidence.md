# UPGRADE-M11A evidence — Release 1 integration assurance

**Baseline:** `5e630906a971218ac522379774d4719f611fb8c8`
**Builds on:** UPGRADE-M11 (uncommitted local implementation)
**Status:** implemented locally — **STOP for coordinator approval** (no commit/push).

## Objectives

| Objective | Outcome |
| --- | --- |
| Explain M10 CI empty predictions | Documented below; distinct from model-fit failure |
| Complete local Release 1 journey | `make industrial-vertical-slice-release1-local` |
| Preserve CI partial-evidence demo | `make industrial-vertical-slice-ci` unchanged |
| Simulated HITL without execution auth | Ledger HR-* with `simulated_reviewer: true` |
| Manifest vs ledger validation split | Manifest frozen at run write; ledger excluded from checksum re-bind |

## Why M10 CI predictions are empty

The CI failure-risk profile (`configs/failure_risk_ci.yaml`) runs on a **minimal cohort** (two machines, 24h horizon). The pipeline writes `failure_risk_predictions.jsonl` only for rows that pass:

- training/calibration eligibility (horizon outcome matured relative to train/cal cutoffs), and
- prospective evaluation eligibility (matured labels, no warmup suppression).

Observed CI attrition yields **`train_eligible_rows=0`** and **`evaluation_eligible_rows=0`**, producing a **0-byte** predictions file (empty-file SHA in manifest). That is **absence of matured evaluation/scoring rows**, not a silent substitute for fitted-model operational scoring. The M10A eval cohort (`failure_risk_m10a_eval.yaml`) retains **populated** prospective rows for Release 1 local demonstration.

## Complete local demonstration command

```bash
make industrial-vertical-slice-release1-local
```

Chains: `failure-risk-m10a-eval` → production-event prep → release1 KPI → release1 anomaly → vertical slice + simulated approve + manifest/ledger validation.

All new generated artefacts stay under **`.generated/`** (CR-2). No M04 generator changes; no historical `data/` mutation.

## Observed run identities (representative local pass)

| Stage | Run ID | Output |
| --- | --- | --- |
| Fault (M10A) | `fault-6048441b775153cc` | `.generated/failure_risk_m10a/fault/raw/` |
| Failure risk (M10A eval) | `FRISK-150a1e326fd569ed` | `.generated/failure_risk_m10a_eval/` |
| Manufacturing KPI (release1) | `KPI-5c2965bcb5da2627` | `.generated/release1_demo/manufacturing_kpi/` |
| Anomaly (release1) | `anomaly-eval-2026.12-upgrade-m11a-release1-anomaly-*` | `.generated/release1_demo/anomaly/` |
| Vertical slice + assurance (closure pass) | `IVS-470da344a4021acf` | `.generated/release1_demo/industrial_vertical_slice_acceptance_rerun/` |
| Prior reviewed run (preserved) | `IVS-8211ea91706853e8` | `.generated/release1_demo/industrial_vertical_slice/` |
| Simulated review (closure pass) | `HR-5bad2e7aa6c58ed7bde3` | `human_review_ledger.jsonl` (append-only) |

## Anchor context (deterministic rule)

| Field | Value |
| --- | --- |
| Machine | `MACH-01-01-01` |
| Decision time | `2026-01-12T14:00:00Z` |
| Sensor event | `FH-005286` |
| Selection rule | `first_flagged_operational_score_with_kpi_coverage_in_eval_window` |

No future failure outcomes are used in anchor selection.

## Evidence summary at anchor

| Signal | Value / status | Provenance |
| --- | --- | --- |
| Telemetry | vibration/temperature at anchor | `synthetic_fault_m04`, manifest-verified |
| Operational anomaly | `combined_operational_anomaly_flag=true` | M05 operational regime |
| OEE (contextual) | ~0.235 (window `release1-m10a-window`) | `synthetic_assumed`, window ends **at** decision instant |
| Failure-risk score | prospective rows at anchor instant (e.g. ~0.188 advisory) | M10A eval; `advisory_low_confidence` |
| Diagnosis disposition | `escalate_for_inspection` | `simulated_grounding_v1`; citations populated |
| Proposal | `MP-*`, `pending_human_review` | no autonomous execution |
| Review | simulated **approve** | **Not** operational human approval |

KPI reporting window: `2026-01-01T00:00:00Z` .. `2026-01-12T14:00:00Z` (ends at or before decision timestamp).

## Integration fixes (M11A)

- Scope multi-machine M10A prediction JSONL to anchor machine in pipeline alignment (not cross-machine contamination).
- Normalize UTC instant matching for failure-risk rows (`observation_instant_matches`).
- **Review ledger integrity:** `--overwrite` is **rejected** when `human_review_ledger.jsonl` already contains decisions; use a fresh `--output-directory` for deterministic reruns without deleting approval history.
- **Release 1 make rerun:** `run_release1_assurance` selects `{output_directory}_acceptance_rerun` when the configured directory already has a reviewed ledger (prior run preserved).
- Clip release1 KPI reporting window end to decision-aligned bound in config.
- **pytest complete-evidence contract:** deterministic lightweight upstream fixture (`tests/support/industrial_vertical_slice_fixtures.py`) — no dependency on pre-existing M10A artefacts.

## Validation commands

```bash
make verify-environment
make structure-check
pytest tests/unit/test_m11_vertical_slice.py tests/unit/test_m11a_release1_assurance.py
make industrial-vertical-slice-release1-local
make industrial-vertical-slice-ci
make validate-industrial-vertical-slice-ci
make quality
make validate-all
uv lock --check
git diff --check
```

## Manifest vs review ledger

- **`validate-existing-run`**: checksums all manifest artefacts **except** `human_review_ledger` (append-only).
- **`validate-review-ledger`**: proposal hash binding, simulated label policy, replay/stale hash rejection (pytest).

Recording a review does not invalidate the run manifest unexpectedly.

## Tests

- `tests/unit/test_m11_vertical_slice.py` — safety cases A–L + ledger overwrite regression (fixture-backed CI partial upstream).
- `tests/unit/test_m11a_release1_assurance.py` — complete-evidence integration fixture + CI partial missingness + ledger guard.

**Requirement:** zero skipped tests in the focused M11/M11A suite.

## Release 1 local demonstration — seven integration stages

1. M10A fault generation (`failure-risk-m10a-eval` fault leg)
2. M10A failure-risk eval scoring
3. Release 1 production-event derivation (`prepare-release1-production-events`)
4. Release 1 manufacturing KPI
5. Release 1 operational anomaly evaluation
6. Industrial vertical slice (catalogue → diagnosis → proposal)
7. Simulated HITL assurance append + manifest / ledger validation

Full **80-machine** Release 1 path remains `make industrial-vertical-slice-release1-local` (separate from pytest fixtures).

## Remaining limitations

- Release 1 **make** target still depends on M10A cohort generation under `.generated/` (by design for local acceptance).
- Multiple sensor-type failure-risk rows may appear at the same observation instant (M10 artefact grain); diagnosis cites each `record_identifier` separately.
- Editable install must resolve `manufacturing_intelligence` in venv (`uv sync` / `uv pip install -e .`).

## Label

**IMPLEMENTED (local)** — dual demonstration A (CI partial) + B (Release 1 complete local).