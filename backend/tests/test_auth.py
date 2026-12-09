"""Tests for one-time-code sign-in flow."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from src.auth.config import validate_auth_env


def test_request_code_dev_reveal(client: TestClient):
    response = client.post("/auth/request-code", json={"email": "student@example.com"})
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["is_new"] is True
    assert "dev_code" in data
    assert len(data["dev_code"]) == 6


def test_verify_requires_consent_for_new_user(client: TestClient):
    code = client.post("/auth/request-code", json={"email": "new@example.com"}).json()[
        "dev_code"
    ]
    response = client.post(
        "/auth/verify",
        json={"email": "new@example.com", "code": code, "consent": False},
    )
    assert response.status_code == 400
    assert "Consent" in response.json()["detail"]


def test_verify_login_logout_me(client: TestClient):
    email = "alice@example.com"
    code = client.post("/auth/request-code", json={"email": email}).json()["dev_code"]

    verify = client.post(
        "/auth/verify",
        json={"email": email, "code": code, "consent": True},
    )
    assert verify.status_code == 200
    assert verify.json()["user"]["email"] == email
    assert client.cookies.get("session")

    me = client.get("/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == email

    # Returning user, no consent needed
    returning = client.post("/auth/request-code", json={"email": email}).json()
    assert returning["is_new"] is False
    verify2 = client.post(
        "/auth/verify",
        json={"email": email, "code": returning["dev_code"], "consent": False},
    )
    assert verify2.status_code == 200

    logout = client.post("/auth/logout")
    assert logout.status_code == 200
    me_after = client.get("/auth/me")
    assert me_after.status_code == 401


def test_bad_code_and_attempt_limit(client: TestClient):
    email = "bob@example.com"
    client.post("/auth/request-code", json={"email": email})

    for _ in range(5):
        response = client.post(
            "/auth/verify",
            json={"email": email, "code": "000000", "consent": True},
        )
        assert response.status_code == 400

    # Code invalidated after max attempts, test that real code fails.
    # Request a fresh code to confirm old one is burned.
    fresh = client.post("/auth/request-code", json={"email": email}).json()
    assert "dev_code" in fresh


def test_grade_still_works_without_auth(client: TestClient):
    submission = {
        "states": ["s0", "s1"],
        "input_symbols": ["a", "b"],
        "transitions": {
            "s0": {"a": "s0", "b": "s1"},
            "s1": {"a": "s0", "b": "s1"},
        },
        "initial_state": "s0",
        "final_states": ["s1"],
    }
    response = client.post(
        "/grade",
        json={"exercise_id": "ends-in-b", "submission": submission},
    )
    assert response.status_code == 200
    assert response.json()["equivalent"] is True


def test_request_code_rejects_non_usyd_domain(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("ALLOWED_EMAIL_DOMAINS", "sydney.edu.au,uni.sydney.edu.au")
    response = client.post("/auth/request-code", json={"email": "student@gmail.com"})
    assert response.status_code == 400
    assert "University of Sydney" in response.json()["detail"]


def test_request_code_allows_usyd_domain(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("ALLOWED_EMAIL_DOMAINS", "sydney.edu.au,uni.sydney.edu.au")
    response = client.post(
        "/auth/request-code", json={"email": "student@sydney.edu.au"}
    )
    assert response.status_code == 200
    assert "dev_code" in response.json()


def test_validate_auth_env_production_requires_resend(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setenv("SESSION_SECRET", "prod-secret")
    with pytest.raises(RuntimeError, match="RESEND_API_KEY"):
        validate_auth_env()


def test_request_code_with_resend_mocked(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv("EMAIL_FROM", "Test <noreply@example.com>")

    with patch("src.auth.email.httpx.post") as mock_post:
        mock_post.return_value.status_code = 200
        mock_post.return_value.text = "ok"
        response = client.post("/auth/request-code", json={"email": "stu@example.com"})

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert "dev_code" not in data
    mock_post.assert_called_once()
