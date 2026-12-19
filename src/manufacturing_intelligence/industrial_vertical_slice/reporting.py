"""Human-readable vertical slice demonstration report."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def write_demonstration_report(
    output_path: Path,
    *,
    run_id: str,
    lineage: dict[str, Any],
    alignment: dict[str, Any],
    diagnosis: dict[str, Any],
    proposal: dict[str, Any],
) -> None:
    lines = [
        "# Industrial intelligence vertical slice (Release 1)",
        "",
        f"**Run ID:** `{run_id}`",
        "",
        "## Integrated flow",
        "",
        "Governed synthetic telemetry (M04) → operational anomaly scores (M05) → "
        "manufacturing KPI context (M07) → prospective failure-risk artefact (M10) → "
        "rules-assisted diagnosis (`simulated_grounding_v1`) → maintenance proposal → "
        "human review gate (`local_gate_v1`, not applied in this run unless ledger present).",
        "",
        "## Source lineage",
        "",
    ]
    for key, value in sorted(lineage.items()):
        lines.append(f"- **{key}:** `{value}`")
    lines.extend(
        [
            "",
            "## Asset / time alignment",
            "",
            f"- Anchor machine: `{alignment.get('anchor', {}).get('machine_id')}`",
            f"- Anchor time: `{alignment.get('anchor', {}).get('observation_time')}`",
            f"- KPI alignment: {alignment.get('kpi_alignment')}",
            f"- Failure-risk alignment: {alignment.get('failure_risk_alignment')}",
            f"- Timestamp order valid: {alignment.get('timestamp_order_valid')}",
            "",
            "## Diagnosis summary",
            "",
            f"- Diagnosis ID: `{diagnosis.get('diagnosis_id')}`",
            f"- Abstention / escalation: `{diagnosis.get('abstention_or_escalation_status')}`",
            f"- Missing evidence: {diagnosis.get('missing_evidence')}",
            "",
            "## Proposal safety",
            "",
            f"- Proposal ID: `{proposal.get('proposal_id')}`",
            f"- Disposition: `{proposal.get('disposition')}`",
            f"- Reviewer required: `{proposal.get('reviewer_required')}`",
            "- Prohibited autonomous execution: "
            f"`{proposal.get('prohibited_autonomous_execution')}`",
            "",
            "## Limitations",
            "",
            "- No LLM, agent runtime, or production RAG.",
            "- Simulated grounding only; M15/M21 deepen diagnosis; M23 deepens HITL.",
            "- CI cohort may omit failure-risk eval rows; see missingness in evidence catalogue.",
            "",
        ]
    )
    output_path.write_text("\n".join(lines), encoding="utf-8")
