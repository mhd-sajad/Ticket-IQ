"""
Only the deployed frontend and localhost may call the API from a browser.
"""
import pytest

from app.core.config import parse_origins


@pytest.mark.parametrize("origin", ["https://ticket-iq-bay.vercel.app", "http://localhost:5173"])
def test_known_origins_are_allowed(client, origin):
    res = client.get("/api/health", headers={"Origin": origin})
    assert res.headers["access-control-allow-origin"] == origin
    assert "access-control-allow-credentials" not in res.headers


def test_other_origins_are_refused(client):
    res = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in res.headers


def test_preflight_allows_the_admin_token_header(client):
    res = client.options("/api/retrain", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type,x-admin-token",
    })
    assert res.status_code == 200


def test_rate_limited_response_is_readable_by_the_frontend(client):
    headers = {"Origin": "http://localhost:5173"}
    for _ in range(121):
        res = client.get("/api/tickets/sample", headers=headers)
    assert res.status_code == 429
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_origins_are_configurable():
    assert parse_origins(" https://a.example/ , http://localhost:3000,") == ["https://a.example", "http://localhost:3000"]
