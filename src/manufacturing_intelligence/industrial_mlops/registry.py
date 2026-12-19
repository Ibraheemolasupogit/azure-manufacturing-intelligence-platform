"""Local versioned model registry with governed lifecycle transitions."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_mlops.definitions import (
    ALLOWED_LIFECYCLE_TRANSITIONS,
    LIFECYCLE_APPROVED_DEMONSTRATION,
    LIFECYCLE_ARCHIVED,
    LIFECYCLE_CANDIDATE,
    LIFECYCLE_REJECTED,
    MODEL_ID_FAILURE_RISK,
)

REGISTRY_FILENAME = "model_registry.json"


@dataclass(frozen=True)
class RegistryVersionRecord:
    model_id: str
    model_version: str
    lifecycle_state: str
    artefact_path: Path
    artefact_sha256: str
    experiment_id: str
    evaluation_evidence_path: Path | None
    promotion_record_path: Path | None
    created_at_utc: str
    champion_of: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "model_version": self.model_version,
            "lifecycle_state": self.lifecycle_state,
            "artefact_path": str(self.artefact_path),
            "artefact_sha256": self.artefact_sha256,
            "experiment_id": self.experiment_id,
            "evaluation_evidence_path": (
                str(self.evaluation_evidence_path) if self.evaluation_evidence_path else None
            ),
            "promotion_record_path": (
                str(self.promotion_record_path) if self.promotion_record_path else None
            ),
            "created_at_utc": self.created_at_utc,
            "champion_of": self.champion_of,
        }


def registry_path(root: Path) -> Path:
    return root / "registry" / REGISTRY_FILENAME


def load_registry(root: Path) -> dict[str, Any]:
    path = registry_path(root)
    if not path.is_file():
        return {
            "model_id": MODEL_ID_FAILURE_RISK,
            "versions": [],
            "approved_champion_version": None,
        }
    return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))


def save_registry(root: Path, payload: dict[str, Any]) -> Path:
    path = registry_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return path


def register_candidate(
    root: Path,
    *,
    model_version: str,
    artefact_path: Path,
    experiment_id: str,
    evaluation_evidence_path: Path | None,
    allowed_artefact_roots: tuple[Path, ...],
) -> RegistryVersionRecord:
    _assert_safe_artefact_path(artefact_path, allowed_artefact_roots)
    if not artefact_path.is_file():
        raise DataContractError(f"Candidate artefact missing: {artefact_path}")
    checksum = sha256_file(artefact_path)
    payload = load_registry(root)
    versions: list[dict[str, Any]] = list(payload.get("versions", []))
    if any(v.get("model_version") == model_version for v in versions):
        raise DataContractError(f"Duplicate model version: {model_version}")
    record = RegistryVersionRecord(
        model_id=str(payload.get("model_id", MODEL_ID_FAILURE_RISK)),
        model_version=model_version,
        lifecycle_state=LIFECYCLE_CANDIDATE,
        artefact_path=artefact_path.resolve(),
        artefact_sha256=checksum,
        experiment_id=experiment_id,
        evaluation_evidence_path=evaluation_evidence_path,
        promotion_record_path=None,
        created_at_utc=datetime.now(tz=UTC).isoformat(),
        champion_of=None,
    )
    versions.append(record.to_dict())
    payload["versions"] = versions
    save_registry(root, payload)
    return record


def apply_promotion_decision(
    root: Path,
    *,
    model_version: str,
    promotion_record_path: Path,
    approved: bool,
) -> RegistryVersionRecord:
    payload = load_registry(root)
    versions: list[dict[str, Any]] = list(payload.get("versions", []))
    target = _find_version(versions, model_version)
    current_state = str(target["lifecycle_state"])
    next_state = LIFECYCLE_APPROVED_DEMONSTRATION if approved else LIFECYCLE_REJECTED
    if next_state not in ALLOWED_LIFECYCLE_TRANSITIONS.get(current_state, frozenset()):
        raise DataContractError(
            f"Invalid lifecycle transition {current_state} -> {next_state} for {model_version}"
        )
    target["lifecycle_state"] = next_state
    target["promotion_record_path"] = str(promotion_record_path.resolve())
    if approved:
        previous = payload.get("approved_champion_version")
        if previous and previous != model_version:
            prior = _find_version(versions, str(previous))
            prior_state = str(prior["lifecycle_state"])
            if prior_state == LIFECYCLE_APPROVED_DEMONSTRATION:
                allowed = ALLOWED_LIFECYCLE_TRANSITIONS.get(prior_state, frozenset())
                if LIFECYCLE_ARCHIVED not in allowed:
                    raise DataContractError("Cannot archive prior champion")
                prior["lifecycle_state"] = LIFECYCLE_ARCHIVED
        payload["approved_champion_version"] = model_version
    payload["versions"] = versions
    save_registry(root, payload)
    return _record_from_dict(target)


def rollback_to_version(
    root: Path,
    *,
    target_version: str,
    rollback_record_path: Path,
) -> RegistryVersionRecord:
    payload = load_registry(root)
    versions: list[dict[str, Any]] = list(payload.get("versions", []))
    target = _find_version(versions, target_version)
    state = str(target["lifecycle_state"])
    if state not in {LIFECYCLE_APPROVED_DEMONSTRATION, LIFECYCLE_ARCHIVED}:
        raise DataContractError(f"Version not eligible for rollback promotion: {target_version}")
    current = payload.get("approved_champion_version")
    if current and current != target_version:
        current_record = _find_version(versions, str(current))
        if str(current_record["lifecycle_state"]) == LIFECYCLE_APPROVED_DEMONSTRATION:
            current_record["lifecycle_state"] = LIFECYCLE_ARCHIVED
    target["lifecycle_state"] = LIFECYCLE_APPROVED_DEMONSTRATION
    target["promotion_record_path"] = str(rollback_record_path.resolve())
    payload["approved_champion_version"] = target_version
    payload["versions"] = versions
    save_registry(root, payload)
    return _record_from_dict(target)


def get_approved_champion(root: Path) -> RegistryVersionRecord | None:
    payload = load_registry(root)
    version = payload.get("approved_champion_version")
    if not version:
        return None
    target = _find_version(list(payload.get("versions", [])), str(version))
    if str(target["lifecycle_state"]) != LIFECYCLE_APPROVED_DEMONSTRATION:
        return None
    return _record_from_dict(target)


def validate_version_integrity(record: RegistryVersionRecord) -> bool:
    if not record.artefact_path.is_file():
        return False
    return sha256_file(record.artefact_path) == record.artefact_sha256


def _find_version(versions: list[dict[str, Any]], model_version: str) -> dict[str, Any]:
    for item in versions:
        if item.get("model_version") == model_version:
            return item
    raise DataContractError(f"Unknown model version: {model_version}")


def _record_from_dict(data: dict[str, Any]) -> RegistryVersionRecord:
    eval_path = data.get("evaluation_evidence_path")
    promo_path = data.get("promotion_record_path")
    return RegistryVersionRecord(
        model_id=str(data["model_id"]),
        model_version=str(data["model_version"]),
        lifecycle_state=str(data["lifecycle_state"]),
        artefact_path=Path(str(data["artefact_path"])),
        artefact_sha256=str(data["artefact_sha256"]),
        experiment_id=str(data["experiment_id"]),
        evaluation_evidence_path=Path(str(eval_path)) if eval_path else None,
        promotion_record_path=Path(str(promo_path)) if promo_path else None,
        created_at_utc=str(data["created_at_utc"]),
        champion_of=data.get("champion_of"),
    )


def _assert_safe_artefact_path(path: Path, allowed_roots: tuple[Path, ...]) -> None:
    resolved = path.resolve()
    if ".." in path.parts:
        raise DataContractError("Path traversal not permitted for model artefacts")
    if not any(_is_under(resolved, root.resolve()) for root in allowed_roots):
        raise DataContractError(f"Artefact path outside allowed roots: {resolved}")


def _is_under(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False
