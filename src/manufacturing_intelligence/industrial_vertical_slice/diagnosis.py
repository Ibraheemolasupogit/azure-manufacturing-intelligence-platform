"""Deterministic rules-assisted structured fault diagnosis."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from manufacturing_intelligence.industrial_vertical_slice.alignment import AlignmentReport
from manufacturing_intelligence.industrial_vertical_slice.definitions import CAPABILITY_STATUS
from manufacturing_intelligence.industrial_vertical_slice.evidence import EvidenceItem


@dataclass(frozen=True)
class StructuredDiagnosis:
    diagnosis_id: str
    payload: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return self.payload


def _citation(item: EvidenceItem) -> dict[str, str]:
    return {
        "evidence_id": item.evidence_id,
        "source_pipeline": item.source_pipeline,
        "record_identifier": item.record_identifier,
        "statement_class": item.statement_class,
    }


def _synthetic_provenance_limitation(profile_version: str, catalogue: list[EvidenceItem]) -> str:
    populated_fr = any(
        item.metric_name == "failure_risk_probability"
        and item.validity_status != "missing"
        and item.metric_value is not None
        for item in catalogue
    )
    profile = profile_version.lower()
    if "release1" in profile or populated_fr:
        return (
            "Synthetic release-profile demonstration evidence "
            "(KPI, anomaly, and prospective failure-risk rows)"
        )
    if "ci" in profile:
        return (
            "Synthetic CI-profile evidence; prospective failure-risk rows may be absent when "
            "evaluation attrition yields zero matured rows"
        )
    return f"Synthetic profile evidence ({profile_version})"


def build_structured_diagnosis(
    *,
    run_id: str,
    alignment: AlignmentReport,
    catalogue: list[EvidenceItem],
    telemetry_rows: list[dict[str, Any]],
    profile_version: str = "",
) -> StructuredDiagnosis:
    anchor = alignment.anchor
    by_metric = {item.metric_name: item for item in catalogue}

    symptoms: list[dict[str, Any]] = []
    counterevidence: list[dict[str, Any]] = []
    missing: list[str] = []

    anomaly_item = by_metric.get("combined_operational_anomaly_flag")
    if anomaly_item and anomaly_item.metric_value is True:
        symptoms.append(
            {
                "description": "Operational anomaly ensemble flagged observation at anchor time",
                "citations": [_citation(anomaly_item)],
                "classification": "MODEL-INFERRED",
            }
        )
    elif anomaly_item:
        counterevidence.append(
            {
                "description": "Operational anomaly ensemble did not flag anchor observation",
                "citations": [_citation(anomaly_item)],
                "classification": "MODEL-INFERRED",
            }
        )

    event_by_id = {str(r.get("sensor_event_id")): r for r in telemetry_rows}
    telemetry_items = [i for i in catalogue if i.source_pipeline == "synthetic_fault_generation"]
    critical = [
        i
        for i in telemetry_items
        if event_by_id.get(i.record_identifier, {}).get("threshold_status") == "critical"
    ]
    for item in critical:
        tel = event_by_id.get(item.record_identifier, {})
        symptoms.append(
            {
                "description": (
                    f"Sensor {tel.get('sensor_type')} measurement exceeded critical threshold"
                ),
                "citations": [_citation(item)],
                "classification": "OBSERVED",
            }
        )

    failure_items = [i for i in catalogue if i.metric_name == "failure_risk_probability"]
    populated_fr = [
        i for i in failure_items if i.validity_status != "missing" and i.metric_value is not None
    ]
    missing_fr = [i for i in failure_items if i.validity_status == "missing"]
    if failure_items and not populated_fr:
        missing.append("prospective_failure_risk_prediction")
    for failure_item in populated_fr:
        symptoms.append(
            {
                "description": (
                    f"Failure-risk advisory score for record {failure_item.record_identifier} "
                    "(uncalibrated sensor/observation grain; "
                    "not a single machine-level probability)"
                ),
                "citations": [_citation(failure_item)],
                "classification": "MODEL-INFERRED",
            }
        )
    if missing_fr and populated_fr:
        counterevidence.append(
            {
                "description": "Some failure-risk evidence rows remain missing at anchor grain",
                "citations": [_citation(item) for item in missing_fr],
                "classification": "UNKNOWN",
            }
        )

    if alignment.kpi_alignment == "missing":
        missing.append("operational_kpi_context")

    hypotheses: list[dict[str, Any]] = []
    if critical:
        hypotheses.append(
            {
                "fault_hypothesis": "accelerated_equipment_degradation",
                "basis": "RULE-ASSISTED",
                "citations": [_citation(item) for item in critical],
                "confidence_limitation": "Hypothesis is rules-assisted; not confirmed root cause",
            }
        )
    if anomaly_item and anomaly_item.metric_value is True:
        hypotheses.append(
            {
                "fault_hypothesis": "latent_operational_anomaly_pattern",
                "basis": "RULE-ASSISTED",
                "citations": [_citation(anomaly_item)],
                "confidence_limitation": "Weak anomaly recall on synthetic CI cohort (M05)",
            }
        )

    abstention = "escalate_for_inspection"
    if not symptoms and missing:
        abstention = "abstain_insufficient_evidence"
    elif alignment.cross_machine_rejections:
        abstention = "abstain_cross_machine_contamination"
    elif not alignment.timestamp_order_valid:
        abstention = "abstain_invalid_timestamp_order"

    inspection_categories = ["visual_inspection", "sensor_calibration_check"]
    if any("vibration" in str(i.metric_name) for i in telemetry_items):
        inspection_categories.append("vibration_analysis")

    stable_id = hashlib.sha256(
        json.dumps(
            {
                "run_id": run_id,
                "machine_id": anchor.machine_id,
                "observation_time": anchor.observation_time,
                "sensor_event_id": anchor.sensor_event_id,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()[:20]

    payload: dict[str, Any] = {
        "diagnosis_id": f"DX-{stable_id}",
        "capability_status": CAPABILITY_STATUS,
        "machine_context": {
            "machine_id": anchor.machine_id,
            "plant_id": anchor.plant_id,
            "line_id": anchor.line_id,
            "observation_time": anchor.observation_time,
            "sensor_event_id": anchor.sensor_event_id,
            "anchor_selection_reason": anchor.selection_reason,
        },
        "observed_symptoms": symptoms,
        "counterevidence": counterevidence,
        "possible_fault_hypotheses": hypotheses,
        "confidence_limitations": [
            "simulated_grounding_v1 — no LLM or agent reasoning",
            _synthetic_provenance_limitation(profile_version, catalogue),
            "Failure-risk scores are not calibrated production probabilities",
        ],
        "missing_evidence": sorted(set(missing)),
        "abstention_or_escalation_status": abstention,
        "recommended_inspection_categories": sorted(set(inspection_categories)),
        "alignment_summary": {
            "kpi_alignment": alignment.kpi_alignment,
            "kpi_notes": alignment.kpi_notes,
            "failure_risk_alignment": alignment.failure_risk_alignment,
            "failure_risk_notes": alignment.failure_risk_notes,
            "timestamp_order_valid": alignment.timestamp_order_valid,
            "cross_machine_rejections": alignment.cross_machine_rejections,
        },
    }
    return StructuredDiagnosis(diagnosis_id=payload["diagnosis_id"], payload=payload)
