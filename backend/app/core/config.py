"""
Configuration settings and paths for TicketIQ.
"""
import os
from pathlib import Path

# Path resolution:
# In repo: backend/app/core/config.py -> APP_DIR = backend/app, ROOT_DIR = repo root
APP_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = APP_DIR.parent
ROOT_DIR = BACKEND_DIR if (BACKEND_DIR / "data").exists() else BACKEND_DIR.parent

# Artifacts directory (runtime models & vectorizer)
if (BACKEND_DIR / "artifacts").exists():
    ARTIFACTS_DIR = BACKEND_DIR / "artifacts"
elif (ROOT_DIR / "backend" / "artifacts").exists():
    ARTIFACTS_DIR = ROOT_DIR / "backend" / "artifacts"
else:
    ARTIFACTS_DIR = Path("/app/artifacts")

# Processed data directory
if (ROOT_DIR / "data" / "processed").exists():
    DATA_DIR = ROOT_DIR / "data" / "processed"
elif (BACKEND_DIR / "data" / "processed").exists():
    DATA_DIR = BACKEND_DIR / "data" / "processed"
else:
    DATA_DIR = Path("/app/data/processed")

# SQLite Database path (TICKETIQ_DB_PATH overrides it, e.g. for tests)
if os.getenv("TICKETIQ_DB_PATH"):
    DB_PATH = Path(os.environ["TICKETIQ_DB_PATH"])
elif (ROOT_DIR / "data").exists():
    DB_PATH = ROOT_DIR / "data" / "ticketiq.db"
elif (BACKEND_DIR / "data").exists():
    DB_PATH = BACKEND_DIR / "data" / "ticketiq.db"
else:
    DB_PATH = Path("/app/data/ticketiq.db")

# VADER lexicon that ships with the repo, so no NLTK download or NLTK_DATA is needed
NLTK_DATA_DIR = BACKEND_DIR / "nltk_data"

SEED_CSV_PATH = DATA_DIR / "seed_tickets.csv"
CRITICAL_THRESHOLD = 0.8924

# A ticket goes to human review when either confidence is below its threshold.
CATEGORY_REVIEW_THRESHOLD = 0.50
URGENCY_REVIEW_THRESHOLD = 0.45


def needs_human_review(category_confidence: float, urgency_confidence: float) -> bool:
    """The only place this rule is defined. Pass unrounded confidences."""
    return category_confidence < CATEGORY_REVIEW_THRESHOLD or urgency_confidence < URGENCY_REVIEW_THRESHOLD


RATE_LIMIT_DEFAULT = "120/minute"
RATE_LIMIT_PREDICT = "60/minute"

# Websites allowed to call the API from a browser. Override with a comma-separated list.
DEFAULT_ALLOWED_ORIGINS = "https://ticket-iq-bay.vercel.app,http://localhost:5173,http://127.0.0.1:5173"


def parse_origins(value: str) -> list[str]:
    return [origin.strip().rstrip("/") for origin in value.split(",") if origin.strip()]


ALLOWED_ORIGINS = parse_origins(os.getenv("ALLOWED_ORIGINS") or DEFAULT_ALLOWED_ORIGINS)
