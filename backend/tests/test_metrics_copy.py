"""
The frontend shows a saved copy of the evaluation results when the API is offline.
It must be the real results, not made-up numbers.
"""
import json

import pytest

from app.core.config import ARTIFACTS_DIR, ROOT_DIR

COPY = ROOT_DIR / "frontend" / "src" / "data" / "metrics.json"


@pytest.mark.skipif(not (ROOT_DIR / "frontend").exists(), reason="not a repo checkout")
def test_frontend_copy_matches_the_real_metrics():
    assert json.loads(COPY.read_text()) == json.loads((ARTIFACTS_DIR / "metrics.json").read_text())
