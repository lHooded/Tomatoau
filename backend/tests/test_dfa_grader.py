"""Tests for the DFA grader and the endpoints used by the student."""

import pytest
from fastapi.testclient import TestClient

from src.grading import DFAGrader


def test_dfa_grader_equivalence_success():
    grader = DFAGrader()

    # DFA accepting words ending in 'a' (the solution to the example question)
    solution = {
        "states": ["q0", "q1"],
        "input_symbols": ["a", "b"],
        "transitions": {"q0": {"a": "q1", "b": "q0"}, "q1": {"a": "q1", "b": "q0"}},
        "initial_state": "q0",
        "final_states": ["q1"],
    }

    # Submission: Same DFA but with different state names (p0, p1)
    submission = {
        "states": ["p0", "p1"],
        "input_symbols": ["a", "b"],
        "transitions": {"p0": {"a": "p1", "b": "p0"}, "p1": {"a": "p1", "b": "p0"}},
        "initial_state": "p0",
        "final_states": ["p1"],
    }

    result = grader.grade(submission, solution)
    assert result.equivalent is True
    assert result.grade == 1.0
    assert result.counterexample is None


def test_dfa_grader_inequivalence():
    grader = DFAGrader()

    # DFA accepting words ending with 'a'
    solution = {
        "states": ["q0", "q1"],
        "input_symbols": ["a", "b"],
        "transitions": {"q0": {"a": "q1", "b": "q0"}, "q1": {"a": "q1", "b": "q0"}},
        "initial_state": "q0",
        "final_states": ["q1"],
    }

    # DFA accepting all words in Sigma* as a test submission
    submission = {
        "states": ["p0"],
        "input_symbols": ["a", "b"],
        "transitions": {"p0": {"a": "p0", "b": "p0"}},
        "initial_state": "p0",
        "final_states": ["p0"],
    }

    result = grader.grade(submission, solution)
    assert result.equivalent is False
    assert result.grade == 0.0
    assert result.counterexample is not None

    # The shortest counterexample should be the empty string "" (solution rejects "",
    # submission accepts "")
    assert result.counterexample == ""
    assert result.feedback == "Your submission incorrectly handles the empty string ε."


def test_dfa_grader_inequivalence_nonempty_counterexample():
    grader = DFAGrader()

    # Solution: DFA accepting words ending in 'a'
    solution = {
        "states": ["q0", "q1"],
        "input_symbols": ["a", "b"],
        "transitions": {"q0": {"a": "q1", "b": "q0"}, "q1": {"a": "q1", "b": "q0"}},
        "initial_state": "q0",
        "final_states": ["q1"],
    }

    # Submission: DFA accepting words starting with "a"
    submission = {
        "states": ["p0", "p1", "p2"],
        "input_symbols": ["a", "b"],
        "transitions": {
            "p0": {"a": "p1", "b": "p2"},
            "p1": {"a": "p1", "b": "p1"},
            "p2": {"a": "p2", "b": "p2"},
        },
        "initial_state": "p0",
        "final_states": ["p1"],
    }

    result = grader.grade(submission, solution)
    assert result.equivalent is False
    # The shortest counterexample in symmetric difference is: - 'a' is accepted by both,
    # so not 'a'. - 'b' is rejected by both, so not 'b'. - 'aa' is accepted by both, so
    # not 'aa'. - 'ab' is accepted by submission but rejected by solution. - 'ba' is
    # rejected by submission but accepted by solution. The grader returns 'ab' under
    # shortlex order, and this test accepts either 'ab' or 'ba'.
    assert result.counterexample in ["ab", "ba"]


def test_dfa_grader_alphabet_mismatch():
    grader = DFAGrader()

    solution = {
        "states": ["q0"],
        "input_symbols": ["a"],
        "transitions": {"q0": {"a": "q0"}},
        "initial_state": "q0",
        "final_states": ["q0"],
    }

    submission = {
        "states": ["p0"],
        "input_symbols": ["a", "b"],
        "transitions": {"p0": {"a": "p0", "b": "p0"}},
        "initial_state": "p0",
        "final_states": ["p0"],
    }

    with pytest.raises(ValueError, match="Alphabet mismatch"):
        grader.grade(submission, solution)


def test_dfa_grader_incomplete_transitions():
    grader = DFAGrader()

    solution = {
        "states": ["q0"],
        "input_symbols": ["a", "b"],
        "transitions": {"q0": {"a": "q0", "b": "q0"}},
        "initial_state": "q0",
        "final_states": ["q0"],
    }

    # Automaton missing transition on 'b'
    submission = {
        "states": ["p0"],
        "input_symbols": ["a", "b"],
        "transitions": {"p0": {"a": "p0"}},
        "initial_state": "p0",
        "final_states": ["p0"],
    }

    with pytest.raises(ValueError, match="Failed to parse DFA"):
        grader.grade(submission, solution)


def test_endpoint_list_exercises(client: TestClient):
    response = client.get("/exercises")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 3

    # Verify no solutions are leaked.
    for ex in data:
        assert "id" in ex
        assert "title" in ex
        assert "prompt" in ex
        assert "exercise_type" in ex
        assert "solution" not in ex


def test_endpoint_get_exercise(client: TestClient):
    response = client.get("/exercises/ends-in-b")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "ends-in-b"
    assert data["title"] == "Strings ending in b"
    assert "solution" not in data


def test_endpoint_get_exercise_not_found(client: TestClient):
    response = client.get("/exercises/nonexistent")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_endpoint_grade_equivalence(client: TestClient):
    # This is the correct automaton for the language "ends in b"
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

    payload = {"exercise_id": "ends-in-b", "submission": submission}
    response = client.post("/grade", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["equivalent"] is True
    assert data["grade"] == 1.0
    assert data["status"] == "graded"


def test_endpoint_grade_inequivalence(client: TestClient):
    # Wrong submission: accepts sigma star (everything).
    submission = {
        "states": ["p0"],
        "input_symbols": ["a", "b"],
        "transitions": {"p0": {"a": "p0", "b": "p0"}},
        "initial_state": "p0",
        "final_states": ["p0"],
    }

    payload = {"exercise_id": "ends-in-b", "submission": submission}
    response = client.post("/grade", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["equivalent"] is False
    assert data["counterexample"] is not None
    assert data["grade"] == 0.0
    assert data["status"] == "graded"


def test_endpoint_grade_exercise_not_found(client: TestClient):
    payload = {
        "exercise_id": "nonexistent",
        "submission": {
            "states": ["q0"],
            "input_symbols": ["a"],
            "transitions": {"q0": {"a": "q0"}},
            "initial_state": "q0",
            "final_states": ["q0"],
        },
    }
    response = client.post("/grade", json=payload)
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_endpoint_invalid_dfa_schema(client: TestClient):
    payload = {
        "exercise_id": "ends-in-b",
        # Missing transitions
        "submission": {
            "states": ["q0"],
            "input_symbols": ["a"],
            "initial_state": "q0",
            "final_states": ["q0"],
        },
    }
    response = client.post("/grade", json=payload)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert isinstance(detail, list)
    assert any("transitions" in str(item.get("loc", [])) for item in detail)


def test_endpoint_incomplete_dfa(client: TestClient):
    payload = {
        "exercise_id": "ends-in-b",
        "submission": {
            "states": ["q0"],
            "input_symbols": ["a", "b"],
            "transitions": {"q0": {"a": "q0"}},
            "initial_state": "q0",
            "final_states": ["q0"],
        },
    }
    response = client.post("/grade", json=payload)
    assert response.status_code == 400
    assert "Failed to parse DFA" in response.json()["detail"]
