"""
Production Retraining Service for TicketIQ.
Safely incorporates human feedback into training, compares it with the live model
on the validation set, and swaps it in only if it does not get worse. The test set is
never used here: choosing models on it would make the reported test scores too optimistic.
"""
from datetime import datetime, timezone
from typing import Dict
from fastapi import HTTPException
import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_fscore_support

from app.core.config import ARTIFACTS_DIR, DATA_DIR
from app.core.database import get_db_connection
from app.services.inference import map_4class, models_store

# How far macro F1 may fall before a retrained model is rejected
MAX_F1_DROP = 0.005


def execute_production_retrain() -> Dict[str, any]:
    """Execute guarded model retrain using accumulated feedback."""
    # 1. Fetch real feedback rows from SQLite
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT r.id, r.ticket_id, r.text, r.corrected_category, r.corrected_urgency
    FROM review_queue r
    WHERE r.corrected_category IS NOT NULL;
    """)
    review_rows = cursor.fetchall()

    cursor.execute("""
    SELECT f.ticket_id, t.text, f.actual_category, f.actual_urgency
    FROM feedback f
    JOIN tickets t ON f.ticket_id = t.id
    WHERE f.actual_category IS NOT NULL;
    """)
    fb_rows = cursor.fetchall()
    conn.close()

    # Feedback is public input: skip any category the live model does not know
    known_labels = set(models_store["cat_model"].classes_)
    total_feedback = []
    seen_texts = set()
    used_review_ids = []
    for r in review_rows:
        txt = r["text"]
        cat = map_4class(r["corrected_category"])
        if txt and cat in known_labels and txt not in seen_texts:
            seen_texts.add(txt)
            total_feedback.append({"text": txt, "category": cat})
            used_review_ids.append(r["id"])

    for r in fb_rows:
        txt = r["text"]
        cat = map_4class(r["actual_category"])
        if txt and cat in known_labels and txt not in seen_texts:
            seen_texts.add(txt)
            total_feedback.append({"text": txt, "category": cat})

    MIN_FEEDBACK_ROWS = 20
    if len(total_feedback) < MIN_FEEDBACK_ROWS:
        raise HTTPException(
            status_code=400,
            detail=f"Not enough feedback to retrain. Found {len(total_feedback)} feedback rows, minimum required is {MIN_FEEDBACK_ROWS}."
        )

    # 2. Load fixed train and validation sets
    train_df = pd.read_csv(DATA_DIR / "train.csv")
    val_df = pd.read_csv(DATA_DIR / "val.csv")

    X_train_orig = train_df["text"].fillna("").tolist()
    y_train_orig = [map_4class(c) for c in train_df["category"]]

    X_val = val_df["text"].fillna("").tolist()
    y_val = [map_4class(c) for c in val_df["category"]]

    # 3. Merge feedback rows into training set
    feedback_df = pd.DataFrame(total_feedback)
    X_train_merged = X_train_orig + feedback_df["text"].tolist()
    y_train_merged = y_train_orig + [map_4class(c) for c in feedback_df["category"]]

    # 4. Evaluate previous live model on the validation set
    tfidf_vec = models_store["tfidf_vec"]
    X_val_vec = tfidf_vec.transform(X_val)
    live_model = models_store["cat_model"]
    prev_preds = live_model.predict(X_val_vec)
    prev_f1 = float(precision_recall_fscore_support(y_val, prev_preds, average="macro", zero_division=0)[2])

    # 5. Train candidate model
    X_train_merged_vec = tfidf_vec.transform(X_train_merged)
    candidate_model = LogisticRegression(C=10.0, class_weight="balanced", max_iter=1000, random_state=42)
    candidate_model.fit(X_train_merged_vec, y_train_merged)

    # 6. Evaluate candidate model on the validation set
    cand_preds = candidate_model.predict(X_val_vec)
    new_f1 = float(precision_recall_fscore_support(y_val, cand_preds, average="macro", zero_division=0)[2])
    f1_delta = round(new_f1 - prev_f1, 4)

    result = {
        "f1_before": round(prev_f1, 4),
        "f1_after": round(new_f1, 4),
        "previous_f1": round(prev_f1, 4),
        "new_f1": round(new_f1, 4),
        "f1_delta": f1_delta,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # 7. Reject a worse model: the live model stays and the feedback stays unused
    if new_f1 < prev_f1 - MAX_F1_DROP:
        return {
            **result,
            "status": "rejected",
            "tickets_used": 0,
            "message": (
                "New model rejected: its macro F1 on the validation set dropped by more than "
                f"{MAX_F1_DROP}. The live model was not changed."
            ),
        }

    # 8. Persist and hot-swap the accepted model, then mark the rows it was trained on
    joblib.dump(candidate_model, ARTIFACTS_DIR / "best_category_model.joblib")
    models_store["cat_model"] = candidate_model

    conn = get_db_connection()
    conn.executemany(
        "UPDATE review_queue SET status = 'used_for_retraining' WHERE id = ?;",
        [(review_id,) for review_id in used_review_ids],
    )
    conn.commit()
    conn.close()

    return {
        **result,
        "status": "completed",
        "tickets_used": len(total_feedback),
        "message": f"New model accepted. Trained with {len(total_feedback)} feedback rows.",
    }
