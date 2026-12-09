"""Tests for the teacher routes, including exercise management, review and marking."""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from src.models import User
from tests.fixtures import CORRECT_ENDS_IN_B, INCOMPLETE_DFA, WRONG_SIGMA_STAR


def _sign_in(client: TestClient, email: str) -> dict:
    code = client.post("/auth/request-code", json={"email": email}).json()["dev_code"]
    verify = client.post(
        "/auth/verify",
        json={"email": email, "code": code, "consent": True},
    )
    assert verify.status_code == 200
    return verify.json()["user"]


def _sign_in_as_teacher(client: TestClient, session: Session, email: str) -> dict:
    user = _sign_in(client, email)
    db_user = session.exec(select(User).where(User.email == email)).one()
    db_user.role = "teacher"
    session.add(db_user)
    session.commit()
    return {**user, "role": "teacher"}


def test_student_forbidden_on_teacher_routes(client: TestClient):
    _sign_in(client, "student@example.com")
    assert client.get("/teacher/exercises").status_code == 403


def test_unauthenticated_teacher_routes(client: TestClient):
    assert client.get("/teacher/exercises").status_code == 401


def test_teacher_list_includes_seeds_not_owned(client: TestClient, session: Session):
    _sign_in_as_teacher(client, session, "teacher@example.com")
    data = client.get("/teacher/exercises").json()
    seed = next(ex for ex in data if ex["id"] == "ends-in-b")
    assert seed["is_owner"] is False
    assert "solution" not in seed
    assert "prompt" not in seed


def test_teacher_create_and_grade(client: TestClient, session: Session):
    _sign_in_as_teacher(client, session, "creator@example.com")
    create = client.post(
        "/teacher/exercises",
        json={
            "id": "my-ends-in-b",
            "title": "My ends in b",
            "prompt": "Accept strings ending in b.",
            "solution": CORRECT_ENDS_IN_B,
        },
    )
    assert create.status_code == 201
    body = create.json()
    assert body["is_owner"] is True
    assert body["solution"] == CORRECT_ENDS_IN_B

    assert "solution" not in client.get("/exercises/my-ends-in-b").json()
    grade = client.post(
        "/grade",
        json={"exercise_id": "my-ends-in-b", "submission": CORRECT_ENDS_IN_B},
    )
    assert grade.status_code == 200
    assert grade.json()["equivalent"] is True


def test_duplicate_slug_conflict(client: TestClient, session: Session):
    _sign_in_as_teacher(client, session, "dup@example.com")
    response = client.post(
        "/teacher/exercises",
        json={
            "id": "ends-in-b",
            "title": "Clash",
            "prompt": "Nope",
            "solution": CORRECT_ENDS_IN_B,
        },
    )
    assert response.status_code == 409


def test_invalid_solution_rejected(client: TestClient, session: Session):
    _sign_in_as_teacher(client, session, "badsol@example.com")
    response = client.post(
        "/teacher/exercises",
        json={
            "id": "bad-dfa",
            "title": "Bad",
            "prompt": "Incomplete",
            "solution": INCOMPLETE_DFA,
        },
    )
    assert response.status_code == 400


def test_non_owner_can_view_but_not_patch(client: TestClient, session: Session):
    _sign_in_as_teacher(client, session, "owner@example.com")
    assert (
        client.post(
            "/teacher/exercises",
            json={
                "id": "owned-ex",
                "title": "Owned",
                "prompt": "Prompt",
                "solution": CORRECT_ENDS_IN_B,
                "visible_to_students": True,
                "max_score": 1,
            },
        ).status_code
        == 201
    )
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, "other@example.com")
    get = client.get("/teacher/exercises/owned-ex")
    assert get.status_code == 200
    assert get.json()["solution"] == CORRECT_ENDS_IN_B
    assert get.json()["is_owner"] is False
    assert (
        client.patch(
            "/teacher/exercises/owned-ex", json={"title": "Hijacked"}
        ).status_code
        == 403
    )


def test_owner_can_patch(client: TestClient, session: Session):
    _sign_in_as_teacher(client, session, "editor@example.com")
    client.post(
        "/teacher/exercises",
        json={
            "id": "editable",
            "title": "Before",
            "prompt": "Old prompt",
            "solution": CORRECT_ENDS_IN_B,
        },
    )
    patch = client.patch(
        "/teacher/exercises/editable",
        json={"title": "After", "prompt": "New prompt"},
    )
    assert patch.status_code == 200
    assert patch.json()["title"] == "After"
    assert patch.json()["prompt"] == "New prompt"


def test_teacher_can_list_seed_submissions(client: TestClient, session: Session):
    student = _sign_in(client, "learner@example.com")
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, "reviewer@example.com")
    response = client.get("/teacher/exercises/ends-in-b/submissions")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["user_id"] == student["id"]
    assert rows[0]["email"] == "learner@example.com"
    assert rows[0]["result"]["equivalent"] is True
    assert rows[0]["submission"] == CORRECT_ENDS_IN_B


def test_teacher_can_list_other_teachers_exercise_submissions(
    client: TestClient, session: Session
):
    _sign_in_as_teacher(client, session, "owner@example.com")
    assert (
        client.post(
            "/teacher/exercises",
            json={
                "id": "shared-review",
                "title": "Shared",
                "prompt": "Prompt",
                "solution": CORRECT_ENDS_IN_B,
                "visible_to_students": True,
            },
        ).status_code
        == 201
    )
    client.post("/auth/logout")

    _sign_in(client, "stu@example.com")
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "shared-review", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, "other-teacher@example.com")
    response = client.get("/teacher/exercises/shared-review/submissions")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_submissions_auth_and_missing_exercise(client: TestClient, session: Session):
    assert client.get("/teacher/exercises/ends-in-b/submissions").status_code == 401
    _sign_in(client, "plain@example.com")
    assert client.get("/teacher/exercises/ends-in-b/submissions").status_code == 403
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, "t@example.com")
    assert (
        client.get("/teacher/exercises/does-not-exist/submissions").status_code == 404
    )


def test_submissions_list_latest_per_student(client: TestClient, session: Session):
    """After two attempts the review list should only display the newer one."""
    _sign_in(client, "repeat@example.com")
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "ends-in-b", "submission": WRONG_SIGMA_STAR},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, "list-teacher@example.com")
    rows = client.get("/teacher/exercises/ends-in-b/submissions").json()
    assert len(rows) == 1
    assert rows[0]["result"]["equivalent"] is True
    assert rows[0]["submission"] == CORRECT_ENDS_IN_B


def test_upsert_mark_on_seed_exercise(client: TestClient, session: Session):
    student = _sign_in(client, "marked@example.com")
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    client.post("/auth/logout")

    teacher = _sign_in_as_teacher(client, session, "marker@example.com")
    sub_id = client.get("/teacher/exercises/ends-in-b/submissions").json()[0]["id"]

    put = client.put(
        f"/teacher/exercises/ends-in-b/marks/{student['id']}",
        json={"score": 1.0, "comment": "Good", "based_on_submission_id": sub_id},
    )
    assert put.status_code == 200
    body = put.json()
    assert body["score"] == 1.0
    assert body["comment"] == "Good"
    assert body["based_on_submission_id"] == sub_id
    assert body["set_by"] == teacher["id"]
    created_at = body["created_at"]

    put2 = client.put(
        f"/teacher/exercises/ends-in-b/marks/{student['id']}",
        json={"score": 0.5, "comment": "Revised", "based_on_submission_id": sub_id},
    )
    assert put2.status_code == 200
    assert put2.json()["score"] == 0.5
    assert put2.json()["comment"] == "Revised"
    assert put2.json()["created_at"] == created_at

    marks = client.get("/teacher/exercises/ends-in-b/marks").json()
    assert len(marks) == 1
    assert marks[0]["score"] == 0.5


def test_cannot_mark_teacher_account(client: TestClient, session: Session):
    """Teacher's own attempts are listed but can't be marked"""
    teacher_a = _sign_in_as_teacher(client, session, "self-grade@example.com")
    assert (
        client.post(
            "/teacher/exercises",
            json={
                "id": "no-teacher-mark",
                "title": "No teacher mark",
                "prompt": "p",
                "solution": CORRECT_ENDS_IN_B,
                "visible_to_students": True,
                "max_score": 1,
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "no-teacher-mark", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    sub_id = client.get("/teacher/exercises/no-teacher-mark/submissions").json()[0][
        "id"
    ]
    assert (
        client.put(
            f"/teacher/exercises/no-teacher-mark/marks/{teacher_a['id']}",
            json={"score": 1.0, "based_on_submission_id": sub_id},
        ).status_code
        == 400
    )


def test_mark_requires_submission_and_matching_based_on(
    client: TestClient, session: Session
):
    """Marks must reference a submission by the same student on the same exercise;
    otherwise a mark could be recorded against someone else's work.
    """
    student = _sign_in(client, "nosub@example.com")
    student_id = student["id"]
    client.post("/auth/logout")

    other = _sign_in(client, "otherstu@example.com")
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, "strict@example.com")
    other_sub = client.get("/teacher/exercises/ends-in-b/submissions").json()[0]["id"]

    assert (
        client.put(
            f"/teacher/exercises/ends-in-b/marks/{student_id}",
            json={"score": 0.0, "based_on_submission_id": other_sub},
        ).status_code
        == 400
    )

    client.post("/auth/logout")
    _sign_in(client, "nosub@example.com")
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "ends-in-b", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, "strict2@example.com")
    rows = client.get("/teacher/exercises/ends-in-b/submissions").json()
    other_row = next(r for r in rows if r["user_id"] == other["id"])
    assert (
        client.put(
            f"/teacher/exercises/ends-in-b/marks/{student_id}",
            json={"score": 0.0, "based_on_submission_id": other_row["id"]},
        ).status_code
        == 400
    )


def test_any_teacher_can_mark_other_teachers_exercise(
    client: TestClient, session: Session
):
    _sign_in_as_teacher(client, session, "ex-owner@example.com")
    assert (
        client.post(
            "/teacher/exercises",
            json={
                "id": "markable",
                "title": "Markable",
                "prompt": "Prompt",
                "solution": CORRECT_ENDS_IN_B,
                "visible_to_students": True,
                "max_score": 1,
            },
        ).status_code
        == 201
    )
    client.post("/auth/logout")

    student = _sign_in(client, "s@markable.example")
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "markable", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, "other-marker@example.com")
    sub_id = client.get("/teacher/exercises/markable/submissions").json()[0]["id"]
    put = client.put(
        f"/teacher/exercises/markable/marks/{student['id']}",
        json={"score": 1.0, "based_on_submission_id": sub_id},
    )
    assert put.status_code == 200


def test_mark_score_out_of_range_rejected(client: TestClient, session: Session):
    teacher = _sign_in_as_teacher(client, session, "score-teacher@example.com")
    assert (
        client.post(
            "/teacher/exercises",
            json={
                "id": "score-bounds",
                "title": "Score bounds",
                "prompt": "x",
                "solution": CORRECT_ENDS_IN_B,
                "visible_to_students": True,
                "max_score": 1,
            },
        ).status_code
        == 201
    )
    client.post("/auth/logout")

    student = _sign_in(client, "score-student@example.com")
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "score-bounds", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, teacher["email"])
    sub_id = client.get("/teacher/exercises/score-bounds/submissions").json()[0]["id"]
    too_high = client.put(
        f"/teacher/exercises/score-bounds/marks/{student['id']}",
        json={"score": 1.5, "based_on_submission_id": sub_id},
    )
    assert too_high.status_code == 400

    nan = client.put(
        f"/teacher/exercises/score-bounds/marks/{student['id']}",
        json={"score": "nan", "based_on_submission_id": sub_id},
    )
    assert nan.status_code == 422


def test_create_defaults_hidden_and_optional_marks(
    client: TestClient, session: Session
):
    teacher = _sign_in_as_teacher(client, session, "defaults@example.com")
    created = client.post(
        "/teacher/exercises",
        json={
            "id": "draft-ex",
            "title": "Draft",
            "prompt": "Hidden by default",
            "solution": CORRECT_ENDS_IN_B,
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["visible_to_students"] is False
    assert body["max_score"] is None

    # A signed-in teacher can access unpublished exercises but they won't show on the
    # public list.
    assert client.get("/exercises/draft-ex").status_code == 200
    assert "draft-ex" not in [e["id"] for e in client.get("/exercises").json()]

    client.post("/auth/logout")
    assert client.get("/exercises/draft-ex").status_code == 404

    _sign_in_as_teacher(client, session, teacher["email"])
    shown = client.patch(
        "/teacher/exercises/draft-ex",
        json={"visible_to_students": True, "max_score": 5},
    )
    assert shown.status_code == 200
    assert shown.json()["visible_to_students"] is True
    assert shown.json()["max_score"] == 5

    client.post("/auth/logout")
    assert client.get("/exercises/draft-ex").status_code == 200
    assert "draft-ex" in [e["id"] for e in client.get("/exercises").json()]

    _sign_in_as_teacher(client, session, teacher["email"])
    cleared = client.patch(
        "/teacher/exercises/draft-ex",
        json={"max_score": None},
    )
    assert cleared.status_code == 200
    assert cleared.json()["max_score"] is None


def test_solution_patch_bumps_revision_and_flags_stale(
    client: TestClient, session: Session
):
    """When a solution is edited, its revision is bumped and attempts graded against the
    old solution are marked as stale in the review list.
    """
    teacher = _sign_in_as_teacher(client, session, "rev-owner@example.com")
    assert (
        client.post(
            "/teacher/exercises",
            json={
                "id": "rev-ex",
                "title": "Revision",
                "prompt": "p",
                "solution": CORRECT_ENDS_IN_B,
                "visible_to_students": True,
            },
        ).status_code
        == 201
    )
    assert client.get("/teacher/exercises/rev-ex").json()["solution_revision"] == 1

    client.post("/auth/logout")
    student = _sign_in(client, "rev-student@example.com")
    grade = client.post(
        "/grade",
        json={"exercise_id": "rev-ex", "submission": CORRECT_ENDS_IN_B},
    )
    assert grade.status_code == 200
    assert "solution_revision" not in grade.json()

    client.post("/auth/logout")
    _sign_in_as_teacher(client, session, teacher["email"])
    patched = client.patch(
        "/teacher/exercises/rev-ex",
        json={"solution": CORRECT_ENDS_IN_B},
    )
    assert patched.status_code == 200
    assert patched.json()["solution_revision"] == 2

    rows = client.get("/teacher/exercises/rev-ex/submissions").json()
    assert len(rows) == 1
    assert rows[0]["user_id"] == student["id"]
    assert rows[0]["solution_revision"] == 1
    assert rows[0]["result_stale"] is True
    assert "solution_revision" not in rows[0]["result"]
    assert rows[0]["role"] == "student"


def test_max_score_patch_rejects_conflicts_with_marks(
    client: TestClient, session: Session
):
    """max_score cannot be cleared or lowered below a mark already given."""
    teacher = _sign_in_as_teacher(client, session, "max-conflict@example.com")
    assert (
        client.post(
            "/teacher/exercises",
            json={
                "id": "max-conflict",
                "title": "Max conflict",
                "prompt": "p",
                "solution": CORRECT_ENDS_IN_B,
                "visible_to_students": True,
                "max_score": 10,
            },
        ).status_code
        == 201
    )
    client.post("/auth/logout")

    student = _sign_in(client, "max-conflict-stu@example.com")
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "max-conflict", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, teacher["email"])
    sub_id = client.get("/teacher/exercises/max-conflict/submissions").json()[0]["id"]
    assert (
        client.put(
            f"/teacher/exercises/max-conflict/marks/{student['id']}",
            json={"score": 8, "based_on_submission_id": sub_id},
        ).status_code
        == 200
    )

    too_low = client.patch(
        "/teacher/exercises/max-conflict",
        json={"max_score": 5},
    )
    assert too_low.status_code == 400

    clear = client.patch(
        "/teacher/exercises/max-conflict",
        json={"max_score": None},
    )
    assert clear.status_code == 400

    ok = client.patch(
        "/teacher/exercises/max-conflict",
        json={"max_score": 8},
    )
    assert ok.status_code == 200
    assert ok.json()["max_score"] == 8


def test_submissions_latest_per_user_only(client: TestClient, session: Session):
    teacher = _sign_in_as_teacher(client, session, "latest-only@example.com")
    assert (
        client.post(
            "/teacher/exercises",
            json={
                "id": "latest-only",
                "title": "Latest only",
                "prompt": "p",
                "solution": CORRECT_ENDS_IN_B,
                "visible_to_students": True,
            },
        ).status_code
        == 201
    )
    client.post("/auth/logout")

    _sign_in(client, "latest-stu@example.com")
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "latest-only", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/grade",
            json={"exercise_id": "latest-only", "submission": CORRECT_ENDS_IN_B},
        ).status_code
        == 200
    )
    client.post("/auth/logout")

    _sign_in_as_teacher(client, session, teacher["email"])
    rows = client.get("/teacher/exercises/latest-only/submissions").json()
    assert len(rows) == 1
