import pytest
from fastapi.testclient import TestClient

from src import app as app_module
from src.api.session_auth import COOKIE_NAME


def _prepare_credentials(monkeypatch):
    monkeypatch.setattr(app_module.app_settings, "web_username", "test-admin")
    monkeypatch.setattr(app_module.app_settings, "web_password", "correct-horse-battery-staple")
    app_module._login_failures.clear()


def test_login_issues_secure_http_only_session_and_logout_revokes_cookie(monkeypatch):
    _prepare_credentials(monkeypatch)
    client = TestClient(app_module.app, base_url="https://testserver")

    login = client.post(
        "/auth/status",
        json={"username": "test-admin", "password": "correct-horse-battery-staple"},
    )
    assert login.status_code == 200
    assert login.json()["authenticated"] is True
    cookie = login.cookies.get(COOKIE_NAME)
    assert cookie
    set_cookie = login.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "secure" in set_cookie
    assert "samesite=strict" in set_cookie

    session = client.get("/auth/session")
    assert session.status_code == 200
    assert session.json() == {"authenticated": True, "username": "test-admin"}
    assert session.headers["cache-control"] == "no-store"

    logout = client.post("/auth/logout", headers={"Origin": "https://testserver"})
    assert logout.status_code == 200
    assert COOKIE_NAME in logout.headers["set-cookie"]
    assert client.get("/auth/session").status_code == 401


def test_login_rejects_invalid_credentials_without_issuing_cookie(monkeypatch):
    _prepare_credentials(monkeypatch)
    client = TestClient(app_module.app)

    response = client.post(
        "/auth/status",
        json={"username": "test-admin", "password": "incorrect-password"},
    )
    assert response.status_code == 401
    assert COOKIE_NAME not in response.cookies


def test_login_rejects_cross_origin_submission(monkeypatch):
    _prepare_credentials(monkeypatch)
    client = TestClient(app_module.app)

    response = client.post(
        "/auth/status",
        headers={"Origin": "https://attacker.example"},
        json={"username": "test-admin", "password": "correct-horse-battery-staple"},
    )
    assert response.status_code == 403
    assert COOKIE_NAME not in response.cookies


def test_login_rate_limit_applies_after_ten_failed_attempts(monkeypatch):
    _prepare_credentials(monkeypatch)
    client = TestClient(app_module.app)
    payload = {"username": "test-admin", "password": "incorrect-password"}

    for _ in range(10):
        assert client.post("/auth/status", json=payload).status_code == 401

    limited = client.post("/auth/status", json=payload)
    assert limited.status_code == 429
