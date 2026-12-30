"""
Rate limits must really apply, and must not be avoidable by faking a header.
"""
import pytest
from fastapi.routing import APIRoute

from app.core.config import RATE_LIMIT_DEFAULT, RATE_LIMIT_PREDICT, ROOT_DIR
from app.main import app

DEFAULT = int(RATE_LIMIT_DEFAULT.split("/")[0])
PREDICT = int(RATE_LIMIT_PREDICT.split("/")[0])


def statuses(client, count, method="GET", path="/api/tickets/sample", **kwargs):
    return [client.request(method, path, **kwargs).status_code for _ in range(count)]


def test_default_limit_applies(client):
    codes = statuses(client, DEFAULT + 1)
    assert codes == [200] * DEFAULT + [429]


@pytest.mark.parametrize("path", ["/api/predict", "/api/models/predict"])
def test_predict_limit_applies(client, path):
    # Empty text is rejected with 400 but still counts, which keeps the test fast.
    body = {"text": " ", "model": "TF-IDF + Naive Bayes"}
    codes = statuses(client, PREDICT + 1, "POST", path, json=body)
    assert codes == [400] * PREDICT + [429]


def test_middleware_can_see_every_api_route(client):
    """SlowAPIMiddleware silently skips routes that are not directly on the app."""
    visible = {r.path for r in app.routes if isinstance(r, APIRoute)}
    documented = set(client.get("/openapi.json").json()["paths"])
    assert documented and documented <= visible


def test_faked_headers_do_not_reset_the_limit_off_render(client, monkeypatch):
    monkeypatch.delenv("RENDER", raising=False)
    for i in range(DEFAULT):
        fake = f"203.0.113.{i}"
        client.get("/api/tickets/sample", headers={"CF-Connecting-IP": fake, "X-Forwarded-For": fake})
    assert client.get("/api/tickets/sample").status_code == 429


def test_on_render_the_edge_header_is_the_key_and_forwarded_for_is_ignored(client, monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    for i in range(DEFAULT):
        client.get(
            "/api/tickets/sample",
            headers={"CF-Connecting-IP": "198.51.100.1", "X-Forwarded-For": f"203.0.113.{i}"},
        )

    def get(ip):
        return client.get("/api/tickets/sample", headers={"CF-Connecting-IP": ip}).status_code

    assert get("198.51.100.1") == 429
    assert get("198.51.100.2") == 200


def test_ipv6_clients_are_grouped_by_64_prefix(client, monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    for i in range(DEFAULT):
        client.get("/api/tickets/sample", headers={"CF-Connecting-IP": f"2001:db8::{i:x}"})

    def get(ip):
        return client.get("/api/tickets/sample", headers={"CF-Connecting-IP": ip}).status_code

    assert get("2001:db8::ffff") == 429
    assert get("2001:db8:0:1::1") == 200


@pytest.mark.skipif(not (ROOT_DIR / "backend" / "Dockerfile").exists(), reason="not a repo checkout")
def test_uvicorn_does_not_trust_forwarded_for():
    """Otherwise uvicorn replaces the client address with a value the client can fake."""
    assert "--no-proxy-headers" in (ROOT_DIR / "backend" / "Dockerfile").read_text()
