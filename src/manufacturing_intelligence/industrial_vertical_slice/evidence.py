"""Governed evidence catalogue types and integrity helpers."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_vertical_slice.definitions import (
    KNOWN_SOURCE_PIPELINES,
    STATEMENT_CLASSES,
    VALIDITY_STATUSES,
)

StatementClass = Literal["OBSERVED", "MODEL-INFERRED", "RULE-ASSISTED", "UNKNOWN"]


def observation_instant_matches(anchor_observation_time: str, candidate: Any) -> bool:
    """True when candidate observation time is the same UTC instant as the anchor."""
    if candidate is None or candidate == "":
        return False
    anchor_ts = pd.Timestamp(anchor_observation_time)
    candidate_ts = pd.Timestamp(cast(Any, candidate))
    if anchor_ts.tzinfo is None:
        anchor_ts = anchor_ts.tz_localize("UTC")
    if candidate_ts.tzinfo is None:
        candidate_ts = candidate_ts.tz_localize("UTC")
    return bool(anchor_ts == candidate_ts)


@dataclass(frozen=True)
class EvidenceItem:
    evidence_id: str
    source_pipeline: str
    source_manifest_path: str
    source_run_id: str
    source_artefact_path: str
    record_identifier: str
    asset_identity: dict[str, str]
    event_time: str
    metric_name: str
    metric_value: Any
    units: str | None
    evidence_checksum: str
    capability_provenance: str
    validity_status: str
    statement_class: StatementClass
    missingness_notes: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "evidence_id": self.evidence_id,
            "source_pipeline": self.source_pipeline,
            "source_manifest_path": self.source_manifest_path,
            "source_run_id": self.source_run_id,
            "source_artefact_path": self.source_artefact_path,
            "record_identifier": self.record_identifier,
            "asset_identity": dict(sorted(self.asset_identity.items())),
            "event_time": self.event_time,
            "metric_name": self.metric_name,
            "metric_value": self.metric_value,
            "units": self.units,
            "evidence_checksum": self.evidence_checksum,
            "capability_provenance": self.capability_provenance,
            "validity_status": self.validity_status,
            "statement_class": self.statement_class,
        }
        if self.missingness_notes:
            payload["missingness_notes"] = self.missingness_notes
        return payload


def _checksum_json_default(value: Any) -> str:
    if isinstance(value, pd.Timestamp):
        return str(value.isoformat())
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def record_checksum(record: dict[str, Any]) -> str:
    canonical = json.dumps(
        record,
        sort_keys=True,
        separators=(",", ":"),
        default=_checksum_json_default,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def evidence_id_from_parts(*parts: str) -> str:
    joined = "|".join(parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:24]


def validate_evidence_item(item: EvidenceItem) -> None:
    if item.source_pipeline not in KNOWN_SOURCE_PIPELINES:
        raise DataContractError(f"Unknown source pipeline: {item.source_pipeline}")
    if item.statement_class not in STATEMENT_CLASSES:
        raise DataContractError(f"Invalid statement_class: {item.statement_class}")
    if item.validity_status not in VALIDITY_STATUSES:
        raise DataContractError(f"Invalid validity_status: {item.validity_status}")


def load_manifest_artefacts(manifest_path: str) -> dict[str, dict[str, Any]]:
    path = manifest_path
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if "artefacts" in manifest:
        artefacts = manifest["artefacts"]
    elif "analytical_evidence" in manifest and "artefacts" in manifest["analytical_evidence"]:
        artefacts = manifest["analytical_evidence"]["artefacts"]
    else:
        raise DataContractError(f"Manifest missing artefacts section: {path}")
    return cast(dict[str, dict[str, Any]], artefacts)


def verify_artefact_checksum(artefact_meta: dict[str, Any], label: str) -> str:
    artefact_path = Path(str(artefact_meta["path"]))
    expected = str(artefact_meta["sha256"])
    actual = sha256_file(artefact_path)
    if actual != expected:
        raise DataContractError(f"Checksum mismatch for {label}: {artefact_path}")
    return actual


def catalogue_sort_key(item: EvidenceItem) -> tuple[str, str, str]:
    return (item.source_pipeline, item.event_time, item.evidence_id)
