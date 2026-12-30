"""
Review queue: no lost tickets, and one confidence rule.
"""
from app.core.database import get_db_connection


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
