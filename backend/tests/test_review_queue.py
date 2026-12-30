"""
Review queue: no lost tickets, and one confidence rule.
"""
import numpy as np
import pytest

from app.core.config import needs_human_review
from app.core.database import get_db_connection
from app.services.inference import models_store


def queued(ticket_id):
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM review_queue WHERE ticket_id = ?;", (ticket_id,)).fetchall()
    conn.close()
    return rows


def add(client, ticket_id):
    return client.post("/api/review/add", json={
        "ticket_id": ticket_id,
        "text": f"Text of {ticket_id}",
        "predicted_category": "Technical",
        "predicted_urgency": "Low",
        "confidence": 0.4,
    }).json()


def test_tickets_with_the_same_last_four_characters_are_both_kept(client):
    first, second = add(client, "TK-AA1234"), add(client, "TK-BB1234")
    assert first["status"] == second["status"] == "added"
    assert first["id"] != second["id"]
    for ticket_id, res in (("TK-AA1234", first), ("TK-BB1234", second)):
        assert [r["id"] for r in queued(ticket_id)] == [res["id"]]


def test_adding_the_same_ticket_twice_keeps_one_row(client):
    first, second = add(client, "TK-SAME01"), add(client, "TK-SAME01")
    assert second == {"status": "exists", "id": first["id"]}
    assert len(queued("TK-SAME01")) == 1


@pytest.mark.parametrize("category, urgency, expected", [
    (0.50, 0.45, False),
    (0.49, 0.90, True),
    (0.90, 0.44, True),
    (0.55, 0.50, False),  # below the old 0.60 rule in database.py
])
def test_review_rule(category, urgency, expected):
    assert needs_human_review(category, urgency) is expected


class FakeModel:
    """Predicts its first class with a fixed confidence."""

    def __init__(self, classes, confidence):
        self.classes_ = np.array(classes)
        rest = (1 - confidence) / (len(classes) - 1)
        self.probs = np.array([[confidence] + [rest] * (len(classes) - 1)])

    def predict_proba(self, X):
        return self.probs


@pytest.mark.parametrize("category, urgency", [(0.55, 0.50), (0.496, 0.90), (0.90, 0.44)])
def test_api_flag_and_queue_always_agree(client, monkeypatch, category, urgency):
    labels = ["Technical", "Customer Service", "Billing and Payments", "Returns and Exchanges"]
    monkeypatch.setitem(models_store, "cat_model", FakeModel(labels, category))
    monkeypatch.setitem(models_store, "urg_model", FakeModel(["Low", "Medium", "High"], urgency))
    data = client.post("/api/predict", json={"text": "The printer is broken"}).json()
    assert data["needs_review"] is needs_human_review(category, urgency)
    assert len(queued(data["ticket_id"])) == int(data["needs_review"])


def test_predictions_with_store_off_are_not_saved(client):
    data = client.post("/api/predict", json={"text": "The printer is broken", "store": False}).json()
    conn = get_db_connection()
    saved = conn.execute("SELECT COUNT(*) FROM tickets WHERE id = ?;", (data["ticket_id"],)).fetchone()[0]
    conn.close()
    assert saved == 0
    assert queued(data["ticket_id"]) == []
