from __future__ import annotations

import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request

from app.models import PredictRequest, PredictResponse
from app.relevance import predict_case


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("relevant-priors-api")

app = FastAPI(
    title="Relevant Priors API",
    version="0.1.0",
    description="Predict whether prior studies should be shown while reading the current examination.",
)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "relevant-priors-api",
        "status": "ok",
        "predict_endpoint": "/predict",
        "health_endpoint": "/health",
    }


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/predict", response_model=PredictResponse)
async def predict(payload: PredictRequest, request: Request) -> PredictResponse:
    request_id = request.headers.get("x-request-id", str(uuid4()))
    start = time.perf_counter()

    case_count = len(payload.cases)
    prior_count = sum(len(case.prior_studies) for case in payload.cases)

    logger.info(
        "predict_request request_id=%s challenge_id=%s schema_version=%s cases=%s priors=%s client=%s",
        request_id,
        payload.challenge_id,
        payload.schema_version,
        case_count,
        prior_count,
        request.client.host if request.client else "unknown",
    )

    predictions = []
    for case in payload.cases:
        predictions.extend(
            predict_case(
                case_id=case.case_id,
                current_study=case.current_study,
                prior_studies=case.prior_studies,
            )
        )

    elapsed_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "predict_response request_id=%s predictions=%s elapsed_ms=%.2f",
        request_id,
        len(predictions),
        elapsed_ms,
    )

    return PredictResponse(predictions=predictions)
