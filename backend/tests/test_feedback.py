"""
Corrections must be stored, and useless ones must be refused.
"""
import re

import pytest

from app.core.config import ROOT_DIR
from app.core.database import get_db_connection
from app.schemas import FeedbackRequest

TYPES = ROOT_DIR / "frontend" / "src" / "types" / "index.ts"


def test_correction_reaches_feedback_and_the_review_queue(client):
    client.post("/api/review/add", json={
        "ticket_id": "TK-FEEDBK", "text": "Charged twice", "predicted_category": "Technical",
        "predicted_urgency": "Low", "confidence": 0.4,
    })
    res = client.post("/api/feedback", json={
        "ticket_id": "TK-FEEDBK", "actual_category": "Billing and Payments", "actual_urgency": "High",
    })
    assert res.status_code == 200
    conn = get_db_connection()
    saved = conn.execute(
        "SELECT actual_category, actual_urgency FROM feedback WHERE ticket_id = 'TK-FEEDBK';").fetchone()
    item = conn.execute(
        "SELECT corrected_category, corrected_urgency, status FROM review_queue WHERE ticket_id = 'TK-FEEDBK';"
    ).fetchone()
    conn.execute("DELETE FROM review_queue WHERE ticket_id = 'TK-FEEDBK';")
    conn.commit()
    conn.close()
    assert tuple(saved) == ("Billing and Payments", "High")
    assert tuple(item) == ("Billing and Payments", "High", "reviewed")


@pytest.mark.parametrize("fields", [
    {},
    {"correct_category": "Technical", "correct_urgency": "Low"},  # what the Triage page used to send
    {"actual_category": "Not a real category"},
])
def test_useless_corrections_are_refused(client, fields):
    assert client.post("/api/feedback", json={"ticket_id": "TK-EMPTY1", **fields}).status_code == 422


@pytest.mark.skipif(not (ROOT_DIR / "frontend").exists(), reason="not a repo checkout")
def test_frontend_sends_field_names_the_api_knows():
    body = re.search(r"interface FeedbackPayload \{(.*?)\}", TYPES.read_text(), re.S).group(1)
    sent = set(re.findall(r"(\w+)\??:", body))
    assert {"ticket_id", "actual_category", "actual_urgency"} <= sent <= set(FeedbackRequest.model_fields)
