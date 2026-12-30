"""
Prediction route for ticket triage.
"""
from fastapi import APIRouter, Request
from app.core.config import RATE_LIMIT_PREDICT
from app.core.rate_limit import limiter
from app.schemas import PredictRequest, PredictionResponse
from app.services.inference import run_ticket_inference

router = APIRouter(tags=["predict"])


@router.post("/api/predict", response_model=PredictionResponse)
@limiter.limit(RATE_LIMIT_PREDICT)
def predict_ticket(request: Request, body: PredictRequest):
    return run_ticket_inference(body.text, store=body.store)
