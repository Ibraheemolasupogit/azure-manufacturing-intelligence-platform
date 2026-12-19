"""Bounded local FastAPI inference surface (no public deployment)."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.industrial_mlops.definitions import (
    DISCLAIMER_LOCAL_MLOPS,
    FEATURE_SCHEMA_VERSION,
)
from manufacturing_intelligence.industrial_mlops.model_artefact import (
    LinearScoringModel,
    load_trusted_linear_model,
)
from manufacturing_intelligence.industrial_mlops.registry import (
    RegistryVersionRecord,
    get_approved_champion,
    validate_version_integrity,
)


class FailureRiskFeatures(BaseModel):
    feature_schema_version: str = Field(..., description="Must match registered model schema")
    features: dict[str, float]


class PredictionResponse(BaseModel):
    correlation_id: str
    model_id: str
    model_version: str
    feature_schema_version: str
    failure_risk_probability: float
    predicted_positive: bool
    advisory_confidence: str
    limitations: list[str]


@dataclass
class InferenceRuntime:
    registry_root: Path
    model_id: str


def create_inference_app(runtime: InferenceRuntime) -> FastAPI:
    app = FastAPI(
        title="Industrial MLOps Local Inference",
        description=DISCLAIMER_LOCAL_MLOPS,
        version="0.1.0",
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> dict[str, Any]:
        champion = get_approved_champion(runtime.registry_root)
        if champion is None:
            return {"ready": False, "reason": "no_approved_model"}
        if not validate_version_integrity(champion):
            return {"ready": False, "reason": "integrity_check_failed"}
        return {"ready": True, "model_version": champion.model_version}

    @app.get("/v1/models/current")
    def current_model() -> dict[str, Any]:
        champion = _require_champion(runtime.registry_root)
        return {
            "model_id": champion.model_id,
            "model_version": champion.model_version,
            "lifecycle_state": champion.lifecycle_state,
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "artefact_sha256": champion.artefact_sha256,
            "limitations": [DISCLAIMER_LOCAL_MLOPS],
        }

    @app.post("/v1/predictions/failure-risk", response_model=PredictionResponse)
    def predict_failure_risk(
        payload: FailureRiskFeatures,
        request: Request,
    ) -> PredictionResponse:
        correlation_id = request.headers.get("X-Correlation-ID", str(uuid.uuid4()))
        started = time.perf_counter()
        champion = _require_champion(runtime.registry_root)
        if not validate_version_integrity(champion):
            raise HTTPException(status_code=503, detail="Model integrity validation failed")
        if payload.feature_schema_version != FEATURE_SCHEMA_VERSION:
            raise HTTPException(status_code=422, detail="Incompatible feature schema version")
        model = _load_champion_model(champion)
        _ = started  # latency captured in monitoring pipeline externally
        try:
            score = model.predict_proba(payload.features)
            alert = score >= model.decision_threshold
        except DataContractError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return PredictionResponse(
            correlation_id=correlation_id,
            model_id=champion.model_id,
            model_version=champion.model_version,
            feature_schema_version=FEATURE_SCHEMA_VERSION,
            failure_risk_probability=score,
            predicted_positive=alert,
            advisory_confidence="low_synthetic_demonstration",
            limitations=[
                DISCLAIMER_LOCAL_MLOPS,
                "Scores are not plant-calibrated production probabilities",
            ],
        )

    return app


def _require_champion(registry_root: Path) -> RegistryVersionRecord:
    champion = get_approved_champion(registry_root)
    if champion is None:
        raise HTTPException(status_code=503, detail="No eligible approved model exists")
    return champion


def _load_champion_model(champion: RegistryVersionRecord) -> LinearScoringModel:
    return load_trusted_linear_model(
        champion.artefact_path,
        expected_sha256=champion.artefact_sha256,
    )
