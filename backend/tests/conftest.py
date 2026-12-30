"""
Shared test setup.

The environment is set before the app is imported, because app.core.config reads it
at import time. Tests must never touch the real SQLite file.
"""
import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

_tmp_dir = tempfile.TemporaryDirectory(prefix="ticketiq-tests-")
os.environ["TICKETIQ_DB_PATH"] = str(Path(_tmp_dir.name) / "test.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.rate_limit import limiter  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def reset_rate_limits():
    limiter.reset()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
