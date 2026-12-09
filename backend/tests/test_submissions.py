"""Test the signed-in submissions persistence in POST /grade."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from src.models import Submission
from tests.fixtures import CORRECT_ENDS_IN_B, INCOMPLETE_DFA, WRONG_SIGMA_STAR


def _sign_in(client: TestClient, email: str = "student@example.com") -> dict:
    code = client.post("/auth/request-code", json={"email": email}).json()["dev_code"]
    verify = client.post(
        "/auth/verify",
        json={"email": email, "code": code, "consent": True},
    )
    assert verify.status_code == 200
    return verify.json()["user"]


def test_guest_grade_creates_no_submission(client: TestClient, session: Session):
    response = client.post(
        "/grade",
        json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
    )
    assert response.status_code == 200
    assert response.json()["equivalent"] is True
    assert session.exec(select(Submission)).all() == []


def test_signed_in_grade_persists_submission(client: TestClient, session: Session):
    user = _sign_in(client)
    response = client.post(
        "/grade",
        json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
    )
    assert response.status_code == 200
    assert response.json()["equivalent"] is True

    rows = session.exec(select(Submission)).all()
    assert len(rows) == 1
    row = rows[0]
    assert str(row.user_id) == user["id"]
    assert row.exercise_id == "ends-in-b"
    assert row.submission == CORRECT_ENDS_IN_B
    assert row.result["equivalent"] is True
    assert row.result["grade"] == 1.0
    assert row.result["status"] == "graded"


def test_signed_in_grades_are_append_only(client: TestClient, session: Session):
    _sign_in(client)
    for _ in range(2):
        response = client.post(
            "/grade",
            json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
        )
        assert response.status_code == 200

    assert len(session.exec(select(Submission)).all()) == 2


def test_inequivalent_grade_still_persists(client: TestClient, session: Session):
    _sign_in(client)
    partial_submission = {**CORRECT_ENDS_IN_B, "final_states": []}
    response = client.post(
        "/grade",
        json={"exercise_id": "ends-in-b", "submission": partial_submission},
    )
    assert response.status_code == 200
    assert response.json()["equivalent"] is False

    rows = session.exec(select(Submission)).all()
    assert len(rows) == 1
    assert rows[0].result["equivalent"] is False
    assert rows[0].result["grade"] == response.json()["grade"]
    assert rows[0].result["grade"] == pytest.approx(0.6288888888888889)
    assert rows[0].result["counterexample"] is not None


def test_invalid_dfa_does_not_persist(client: TestClient, session: Session):
    _sign_in(client)
    response = client.post(
        "/grade",
        json={"exercise_id": "ends-in-b", "submission": INCOMPLETE_DFA},
    )
    assert response.status_code == 400
    assert session.exec(select(Submission)).all() == []


def test_latest_submission_requires_auth(client: TestClient):
    response = client.get("/submissions/me/latest", params={"exercise_id": "ends-in-b"})
    assert response.status_code == 401


def test_latest_submission_requires_exercise_id(client: TestClient):
    _sign_in(client)
    response = client.get("/submissions/me/latest")
    assert response.status_code == 422


def test_latest_submission_404_when_none(client: TestClient):
    _sign_in(client)
    response = client.get("/submissions/me/latest", params={"exercise_id": "ends-in-b"})
    assert response.status_code == 404


def test_latest_submission_returns_newest(client: TestClient):
    _sign_in(client)
    first = client.post(
        "/grade",
        json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
    )
    assert first.status_code == 200
    second = client.post(
        "/grade",
        json={"exercise_id": "ends-in-b", "submission": WRONG_SIGMA_STAR},
    )
    assert second.status_code == 200

    response = client.get("/submissions/me/latest", params={"exercise_id": "ends-in-b"})
    assert response.status_code == 200
    body = response.json()
    assert body["exercise_id"] == "ends-in-b"
    assert body["submission"] == WRONG_SIGMA_STAR
    assert body["result"]["equivalent"] is False
    assert body["result"]["grade"] == second.json()["grade"] == 0.0
    assert "id" in body
    assert "created_at" in body


def test_latest_submission_round_trip_fidelity(client: TestClient):
    """Saved submission JSON round-trips without loss (restore input for serialize)."""
    _sign_in(client)
    grade = client.post(
        "/grade",
        json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
    )
    assert grade.status_code == 200

    latest = client.get("/submissions/me/latest", params={"exercise_id": "ends-in-b"})
    assert latest.status_code == 200
    assert latest.json()["submission"] == CORRECT_ENDS_IN_B
