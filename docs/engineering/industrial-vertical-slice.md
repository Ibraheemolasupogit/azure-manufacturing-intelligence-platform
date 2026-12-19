# Industrial vertical slice (Release 1)

Deterministic integration of governed M04/M05/M07/M10 artefacts into one local-first evidence flow ending in rules-assisted diagnosis, a bounded maintenance proposal, and optional `local_gate_v1` human review.

## Capability labels

| Label | Value |
| --- | --- |
| Diagnosis grounding | `simulated_grounding_v1` |
| Human review | `hitl_status: local_gate_v1` |
| Evidence contract | `industrial_vertical_slice_evidence.v1` |

## Execution

```bash
make industrial-vertical-slice-ci
make validate-industrial-vertical-slice-ci
```

Upstream dependencies (same order as CI): `generate-fault-ci`, `anomaly-evaluation-ci`, `manufacturing-kpi-ci`, `failure-risk-ci`.

Outputs: `.generated/ci/industrial_vertical_slice/`

### Release 1 local complete demonstration (M11A)

```bash
make industrial-vertical-slice-release1-local
```

Reuses M10A fault/eval cohort, derives production events under `.generated/release1_demo/`, and runs slice + simulated reviewer assurance. Manifest validation excludes the append-only ledger from frozen checksums; ledger integrity is validated separately (`--validate-review-ledger`).

| Artefact | Purpose |
| --- | --- |
| `integrated_evidence_catalogue.json` | Versioned evidence items with checksums and lineage |
| `structured_fault_diagnosis.json` | Rules-assisted diagnosis with citations |
| `maintenance_proposal.json` | Bounded recommendation packet (not a work order) |
| `human_review_ledger.jsonl` | Append-only reviewer decisions |
| `alignment_report.json` | Asset/time compatibility and missingness |
| `industrial_vertical_slice_manifest.json` | Run manifest and artefact hashes |

## Manual human review

```bash
.venv/bin/python -m manufacturing_intelligence.industrial_vertical_slice \
  --record-review \
  --proposal-path .generated/ci/industrial_vertical_slice/maintenance_proposal.json \
  --ledger-path .generated/ci/industrial_vertical_slice/human_review_ledger.jsonl \
  --reviewer-id "<your-id>" \
  --decision approve \
  --reason "Documented local demonstration only"
```

Approval is **not** execution authorisation. CI tests use `simulated-ci-reviewer-v1` only inside pytest.

## Safety boundaries

- No LLM calls, agents, embeddings, or vector databases.
- No autonomous shutdown, CMMS submission, or inventory reservation.
- Operational anomaly path excludes `batch_diagnostic` scores.
- Failure-risk scores are advisory and may be absent in CI eval partitions.

## Later milestones

- **M15 / M21** — grounded diagnosis agents and deeper RAG.
- **M23** — enterprise HITL policy engine replacing `local_gate_v1`.