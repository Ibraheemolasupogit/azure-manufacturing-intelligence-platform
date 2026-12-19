# UPGRADE-M11 evidence — Release 1 vertical slice

**Baseline:** `5e630906a971218ac522379774d4719f611fb8c8`
**Status:** implemented locally — **awaiting coordinator review** (no commit/push).

## Deliverables

| Item | Location |
| --- | --- |
| Integration module | `src/manufacturing_intelligence/industrial_vertical_slice/` |
| CI config | `configs/industrial_vertical_slice_ci.yaml` |
| Evidence contract | `data/contracts/industrial_vertical_slice_evidence.v1.json` |
| Make target | `make industrial-vertical-slice-ci` |
| Tests | `tests/unit/test_m11_vertical_slice.py` (cases A–L) |
| Engineering doc | `docs/engineering/industrial-vertical-slice.md` |
| Trade-off | `docs/trade-offs/td-m11-grounding-and-human-review.md` |

## Commands (local verification)

```bash
make verify-environment
make structure-check
make industrial-vertical-slice-ci
make validate-industrial-vertical-slice-ci
make quality
```

## Acceptance mapping

| Requirement | Evidence |
| --- | --- |
| Governed evidence catalogue with checksums | `integrated_evidence_catalogue.json` + upstream manifest verification |
| Temporal/asset alignment explicit | `alignment_report.json` |
| Rules-assisted diagnosis, no LLM | `capability_status: simulated_grounding_v1` |
| Maintenance proposal safety flags | `reviewer_required`, `prohibited_autonomous_execution` |
| local_gate_v1 ledger | `human_review.py`, CLI `--record-review`, pytest simulated reviewer |
| CI wired after M05/M07/M10 | `.github/workflows/ci.yml` |

## UPGRADE-M11A follow-on

Release 1 **complete local** integration assurance (dual CI + local demos) is documented in `upgrade-m11a-evidence.md` with `make industrial-vertical-slice-release1-local`.

## Known limitations

- Anchor machine may lack portfolio KPI row (disjoint CI fault vs production events) — abstention/escalation path exercised.
- Failure-risk predictions empty in CI — missingness recorded per M10A assurance.
- Simulated grounding only until M15/M21/M23.