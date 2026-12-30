"""
A clean checkout must run the tests without extra setup or side effects.
"""
import os
import subprocess
import sys
from pathlib import Path

from app.core.config import BACKEND_DIR, DB_PATH, ROOT_DIR


def test_tests_use_a_temporary_database(client):
    assert DB_PATH == Path(os.environ["TICKETIQ_DB_PATH"])
    assert DB_PATH.exists()
    assert ROOT_DIR not in DB_PATH.parents


def test_sentiment_works_without_nltk_data_variable(tmp_path):
    """Run in a fresh process with no NLTK_DATA and an empty home directory."""
    env = {k: v for k, v in os.environ.items() if k != "NLTK_DATA"}
    env.update(HOME=str(tmp_path), PYTHONPATH=str(BACKEND_DIR))
    code = "from app.services.sentiment import analyze_sentiment as a; print(a('This is terrible')['label'])"
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "negative"
