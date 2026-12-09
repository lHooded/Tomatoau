"""This tests that the backend GRADERS and frontend MODELS registries stay in sync. It also
tests that the stub exercise type works end to end.
"""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from src.grading import GRADERS
from src.models import User
from tests.fixtures import CORRECT_ENDS_IN_B


def _sign_in_as_teacher(client: TestClient, session: Session, email: str) -> None:
    code = client.post("/auth/request-code", json={"email": email}).json()["dev_code"]
    client.post("/auth/verify", json={"email": email, "code": code, "consent": True})
    db_user = session.exec(select(User).where(User.email == email)).one()
    db_user.role = "teacher"
    session.add(db_user)
    session.commit()


def test_meta_exposes_app_env(client: TestClient):
    data = client.get("/meta").json()
    assert data["app_env"] in ("development", "production", "test")
    assert set(data["supported_exercise_types"]) == set(GRADERS)


def test_graders_keys_match_frontend_models():
    """This tests that every backend grader has an equivalent frontend model, and vice
    versa. Keys are read from the frontend registry file to prevent this from having to
    be updated when a type is added.
    """
    import re
    from pathlib import Path

    models_ts = (
        Path(__file__).resolve().parents[2]
        / "frontend"
        / "src"
        / "lib"
        / "models"
        / "index.ts"
    )
    text = models_ts.read_text()
    block = re.search(r"export const MODELS[^=]*=\s*\{([^}]+)\}", text, re.DOTALL)
    assert block is not None, "MODELS object not found in frontend models index"
    keys = set(re.findall(r"^\s*([A-Za-z_][\w]*)\s*:", block.group(1), re.MULTILINE))
    assert keys == set(GRADERS)


def test_dfa_canonical_json_round_trip(client: TestClient):
    """The JSON structure produced by the FE dfa model must validate and grade on the BE."""
    grader = GRADERS["dfa"]
    grader.validate(CORRECT_ENDS_IN_B)
    result = grader.grade(CORRECT_ENDS_IN_B, CORRECT_ENDS_IN_B)
    assert result.equivalent is True

    response = client.post(
        "/grade",
        json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
    )
    assert response.status_code == 200
    assert response.json()["equivalent"] is True


def test_stub_create_and_grade(client: TestClient, session: Session):
    _sign_in_as_teacher(client, session, "stub-teacher@example.com")
    solution = {"value": "hello"}
    create = client.post(
        "/teacher/exercises",
        json={
            "id": "stub-hello",
            "title": "Stub hello",
            "prompt": "Match the stub value.",
            "exercise_type": "stub",
            "solution": solution,
            "visible_to_students": False,
        },
    )
    assert create.status_code == 201
    assert create.json()["exercise_type"] == "stub"

    # An exercise that's not been published doesn't appear in the list of exercises for
    # a student.
    ids = {ex["id"] for ex in client.get("/exercises").json()}
    assert "stub-hello" not in ids

    # but the signed-in teacher can grade directly against it
    ok = client.post(
        "/grade", json={"exercise_id": "stub-hello", "submission": solution}
    )
    assert ok.status_code == 200
    assert ok.json()["equivalent"] is True

    bad = client.post(
        "/grade",
        json={"exercise_id": "stub-hello", "submission": {"value": "nope"}},
    )
    assert bad.status_code == 200
    assert bad.json()["equivalent"] is False


def test_stub_invalid_schema_422(client: TestClient, session: Session):
    _sign_in_as_teacher(client, session, "stub-bad@example.com")
    response = client.post(
        "/teacher/exercises",
        json={
            "id": "stub-bad",
            "title": "Bad stub",
            "prompt": "x",
            "exercise_type": "stub",
            "solution": {"value": ""},
        },
    )
    assert response.status_code == 422


def test_dfa_rejects_multi_char_symbols():
    from pydantic import ValidationError

    grader = GRADERS["dfa"]
    bad = {
        "states": ["q0"],
        "input_symbols": ["ab"],
        "transitions": {"q0": {"ab": "q0"}},
        "initial_state": "q0",
        "final_states": ["q0"],
    }
    try:
        grader.validate(bad)
        raise AssertionError("expected ValidationError")
    except ValidationError as e:
        assert "single character" in str(e).lower()
