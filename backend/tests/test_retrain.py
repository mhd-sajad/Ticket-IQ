"""
Retraining: admin only, judged on validation data, and honest when it rejects a model.
"""
import joblib
import pandas as pd
import pytest
from sklearn.dummy import DummyClassifier

from app.core.config import DATA_DIR, ROOT_DIR
from app.core.database import get_db_connection
from app.services import retrain
from app.services.inference import models_store

TOKEN = "test-admin-token"
HEADERS = {"X-Admin-Token": TOKEN}
LABELS = ["Technical", "Customer Service", "Billing and Payments", "Returns and Exchanges"]


@pytest.fixture
def admin(monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", TOKEN)


def insert_reviewed(prefix, count, category=None):
    conn = get_db_connection()
    conn.executemany(
        """INSERT INTO review_queue VALUES (?, ?, ?, 'Technical', 'Low', ?, 'Low', 'reviewed', 0.4, '2026-10-01')""",
        [(f"{prefix}-{i}", f"T-{prefix}-{i}", f"{prefix} printer issue {i}", category or LABELS[i % 4])
         for i in range(count)],
    )
    conn.commit()
    conn.close()


def status_counts(prefix):
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT status, COUNT(*) FROM review_queue WHERE id LIKE ? GROUP BY status;", (f"{prefix}-%",)
    ).fetchall()
    conn.close()
    return dict(tuple(r) for r in rows)


@pytest.fixture
def sandbox(client, admin, monkeypatch, tmp_path):
    """Small data without a test.csv, a separate artifacts folder and 24 corrected tickets."""
    pd.read_csv(DATA_DIR / "train.csv", nrows=600).to_csv(tmp_path / "train.csv", index=False)
    pd.read_csv(DATA_DIR / "val.csv", nrows=400).to_csv(tmp_path / "val.csv", index=False)
    monkeypatch.setattr(retrain, "DATA_DIR", tmp_path)
    monkeypatch.setattr(retrain, "ARTIFACTS_DIR", tmp_path)
    monkeypatch.setitem(models_store, "cat_model", models_store["cat_model"])  # restored afterwards
    insert_reviewed("FIX", 24)
    yield tmp_path
    conn = get_db_connection()
    conn.execute("DELETE FROM review_queue WHERE id LIKE 'FIX-%' OR id LIKE 'BAD-%';")
    conn.commit()
    conn.close()


def test_refused_when_admin_token_is_unset(client, monkeypatch):
    for value in (None, "", "  "):
        monkeypatch.delenv("ADMIN_TOKEN", raising=False)
        if value is not None:
            monkeypatch.setenv("ADMIN_TOKEN", value)
        res = client.post("/api/retrain", headers={"X-Admin-Token": value or ""})
        assert res.status_code == 503
        assert "turned off" in res.json()["detail"]


@pytest.mark.parametrize("headers", [{}, {"X-Admin-Token": "wrong"}, {"X-Admin-Token": ""}])
def test_refused_without_the_right_token(client, admin, headers):
    assert client.post("/api/retrain", headers=headers).status_code == 401


def test_needs_at_least_20_corrections(client, admin):
    res = client.post("/api/retrain", headers=HEADERS)
    assert res.status_code == 400
    assert "Not enough feedback" in res.json()["detail"]


def test_better_model_is_accepted(client, sandbox):
    # A live model that always answers "Technical" is easy to beat.
    models_store["cat_model"] = DummyClassifier(strategy="constant", constant="Technical").fit([[0]] * 4, LABELS)
    insert_reviewed("BAD", 3, category="Not a real category")

    data = client.post("/api/retrain", headers=HEADERS).json()

    assert data["status"] == "completed"
    assert data["new_f1"] > data["previous_f1"]
    saved = joblib.load(sandbox / "best_category_model.joblib")
    assert set(saved.classes_) == set(models_store["cat_model"].classes_) == set(LABELS)
    assert status_counts("FIX") == {"used_for_retraining": 24}
    assert status_counts("BAD") == {"reviewed": 3}


def test_worse_model_is_rejected_and_nothing_changes(client, sandbox):
    # The real live model beats one trained on only 600 tickets.
    live = models_store["cat_model"]

    data = client.post("/api/retrain", headers=HEADERS).json()

    assert data["status"] == "rejected"
    assert data["tickets_used"] == 0
    assert "rejected" in data["message"]
    assert data["new_f1"] < data["previous_f1"]
    assert models_store["cat_model"] is live
    assert not (sandbox / "best_category_model.joblib").exists()
    assert status_counts("FIX") == {"reviewed": 24}


@pytest.mark.skipif(not (ROOT_DIR / "backend" / "Dockerfile").exists(), reason="not a repo checkout")
def test_docker_image_contains_the_data_retraining_needs():
    dockerfile = (ROOT_DIR / "backend" / "Dockerfile").read_text()
    assert "data/processed/train.csv" in dockerfile
    assert "data/processed/val.csv" in dockerfile
