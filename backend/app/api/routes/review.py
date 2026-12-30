"""
Human-in-the-loop review queue and retraining routes.
"""
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends
from app.core.auth import require_admin
from app.core.database import add_review_item, get_db_connection, get_review_items
from app.schemas import AddReviewItemRequest, RetrainRequest, RetrainResult, ReviewItemSchema
from app.services.retrain import execute_production_retrain

router = APIRouter(tags=["review"])


@router.get("/api/review", response_model=List[ReviewItemSchema])
def get_review_queue():
    return get_review_items()


@router.post("/api/review/add")
def add_review_queue_item(body: AddReviewItemRequest):
    conn = get_db_connection()
    review_id, added = add_review_item(
        conn,
        ticket_id=body.ticket_id,
        text=body.text,
        category=body.predicted_category,
        urgency=body.predicted_urgency,
        confidence=body.confidence,
        created_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
    )
    conn.commit()
    conn.close()
    return {"status": "added" if added else "exists", "id": review_id}


@router.post("/api/retrain", response_model=RetrainResult, dependencies=[Depends(require_admin)])
def trigger_retrain(body: Optional[RetrainRequest] = None):
    return execute_production_retrain()
