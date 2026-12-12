# UPGRADE-M07 evidence — manufacturing KPI and OEE engine

**Authorised baseline:** `64d433f` (hosted CI **47485543999** SUCCESS). **Mode:** local — **no commit/push.**

**Assurance pass:** 2026-12-12 (resume); **M07A pre-commit:** 2026-12-12 — trailing whitespace cleanup; line mixed-ideal-cycle targets performance (not availability); documentation provenance/terminology.

## Implementation

| Area | Location |
| --- | --- |
| KPI definition version `1.0.0` | `manufacturing_kpi/definitions.py` |
| OEE components + aggregation | `manufacturing_kpi/calculations.py`, `engine.py` |
| Time evidence contract | `data/contracts/production_time_evidence.v1.json` |
| Synthetic supplemental schedules | `synthetic_time_evidence.py` (`.generated` only) |
| Pipeline + manifest + validate-existing | `pipeline.py`, `manifest.py`, `existing_run.py` |
| CI profile | `configs/manufacturing_kpi_ci.yaml`, `make manufacturing-kpi-ci` |

## Metric disposition

| Metric | Status |
| --- | --- |
| Output / accepted / rejected / planned quantities | **Measured** from portfolio production events |
| Good-unit ratio, scrap proxy | **Proxy** (accepted÷produced; not first-pass yield) |
| Throughput (units / production hour) | **Measured** when run time > 0 |
| Availability / performance / OEE | **Computed** when governed time evidence exists; **null** + reason when not; **field-measured** only with observed time evidence (`observed_*`), not CI synthetic schedules |
| MTBF, MTTR, takt, energy, inventory turnover, COPQ | **Unavailable** (documented deferral) |

## CI profile snapshot (`manufacturing_kpi_ci.yaml`)

| Field | Value |
| --- | --- |
| Deterministic run ID | `KPI-ca66e193b4401db5` |
| Production event input | Tracked `data/interim/accepted/production_events.jsonl` (historical interim; not CI `ingest-ci` output) |
| Time evidence input | Synthetic supplemental (`.generated/ci/manufacturing_kpi/production_time_evidence.jsonl`) |
| Machine KPI records | **168** (6 machines, one per line × 28 production-order intervals each) |
| OEE computable / null (`oee_status`) | **168** / **0** — all components computable under **synthetic-assumed** time evidence (not independent shop-floor measurement) |
| `evidence_class` on machine rows | **168** × `synthetic_assumed` |
| `machine_kpi_records.jsonl` SHA-256 | `d69af5f5b9ba64641b93bb37e6403404411681c05031dd487caeb8d709ea7419` |
| Line / plant KPI records | **6** / **3** (`line_kpi_records.jsonl`, `plant_kpi_records.jsonl`) |
| Output root | `.generated/ci/manufacturing_kpi/` |

## Reference OEE (verified)

| Case | Availability | Performance | Quality | OEE |
| --- | --- | --- | --- | --- |
| Unit reference (`test_reference_oee_identity`) | 3000÷3600 ≈ 0.8333 | (30×100)÷3000 = 1.0 | 95÷100 = 0.95 | ≈ **0.7917** |
| CI sample machine `MACH-01-02-02` | 0.9889 | 0.1881 | 0.9140 | **0.1700** |
| Plant rollup (ratio-of-sums, portfolio window) | — | — | — | **0.1928** (`ratio_of_sums_portfolio`, 56 machines) |

Aggregation policy recorded in `kpi_validation_report.json`: line **ratio_of_sums**; plant **ratio_of_sums_portfolio**; forbidden unweighted mean of machine OEE percentages.

## Validation record (local)

| Gate | Result |
| --- | --- |
| Focused M07 tests | PASS (**13** tests; includes mixed-ideal-cycle line aggregation) |
| `.venv/bin/python -m pytest` | PASS (**278** passed, **0** skipped, **82%** coverage; M07A after line-aggregation fix) |
| `make quality` | PASS |
| `make validate-all` | PASS |
| CI-equivalent smoke (hosted workflow parity, M04→release, `ingest-ci`) | PASS |
| `make verify-environment` / `uv lock --check` / `git diff --check` | PASS |
| M06D subprocess coverage isolation | PASS (`test_manufacturing_kpi_pipeline` uses `env_without_pytest_cov`; full pytest coverage **82%**) |
| Historical PRE=POST | PASS — `reports/data_quality_report.md` `f1b42ca4abfc62af7de59d9e296b50a1266e163689d5616fc0c3b067a6085c9e`; `production_events.jsonl` `d080144473f757c435a5f2f1151001f1cd7de3b1ed44a7ed53680b074d975483`; `git diff reports data outputs` empty |

**Local macOS note:** if `verify-environment` reports a non-importable editable install, run `make install` (clears `.venv` hidden flags) before pytest.

## Local verdict

**LOCAL GO** for UPGRADE-M07 coordinator review.