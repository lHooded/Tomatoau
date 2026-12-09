"""NFA grading: determinise and then reuse the DFA pipeline without DFA editing."""

import pytest
from pydantic import ValidationError

from src.grading import GRADERS

GRADER = GRADERS["nfa"]

# Strings over {a, b} ending in "ab", guessed with ε moves and nondeterminism.
ENDS_IN_AB = {
    "states": ["p", "q", "r", "s"],
    "input_symbols": ["a", "b"],
    "transitions": {
        "p": {"": ["q"]},
        "q": {"a": ["q", "r"], "b": ["q"]},
        "r": {"b": ["s"]},
    },
    "initial_state": "p",
    "final_states": ["s"],
}

# NFA format solution that is actually a DFA
ENDS_IN_AB_DFA_SHAPED = {
    "states": ["0", "1", "2"],
    "input_symbols": ["a", "b"],
    "transitions": {
        "0": {"a": ["1"], "b": ["0"]},
        "1": {"a": ["1"], "b": ["2"]},
        "2": {"a": ["1"], "b": ["0"]},
    },
    "initial_state": "0",
    "final_states": ["2"],
}

# Strings ending in b. Wrong, shortest counterexample is b.
ENDS_IN_B = {
    "states": ["q", "s"],
    "input_symbols": ["a", "b"],
    "transitions": {"q": {"a": ["q"], "b": ["q", "s"]}},
    "initial_state": "q",
    "final_states": ["s"],
}


def test_validate_accepts_partial_and_epsilon_transitions():
    GRADER.validate(ENDS_IN_AB)


def test_equivalent_nfas_grade_one():
    result = GRADER.grade(ENDS_IN_AB, ENDS_IN_AB_DFA_SHAPED)
    assert result.equivalent is True
    assert result.grade == 1.0


def test_counterexample_is_shortest():
    result = GRADER.grade(ENDS_IN_B, ENDS_IN_AB)
    assert result.equivalent is False
    assert result.counterexample == "b"
    assert result.grade is not None and 0.0 <= result.grade < 1.0


def test_empty_string_counterexample():
    accepts_empty = {**ENDS_IN_AB, "final_states": ["s", "p"]}
    assert GRADER.find_counterexample(accepts_empty, ENDS_IN_AB) == ""


def test_dfa_edit_distance_is_not_used(monkeypatch):
    import src.grading.dfa as dfa_module

    def fail(*args, **kwargs):
        raise AssertionError("DFA edit distance must not run for NFAs")

    monkeypatch.setattr(dfa_module, "_dfa_edit_distance", fail)
    GRADER.partial_grade(ENDS_IN_B, ENDS_IN_AB)


@pytest.mark.parametrize(
    "bad",
    [
        {**ENDS_IN_AB, "input_symbols": ["ab"]},
        {**ENDS_IN_AB, "transitions": {"p": {"a": "q"}}},
    ],
)
def test_schema_errors(bad):
    with pytest.raises(ValidationError):
        GRADER.validate(bad)


def test_unknown_target_state_is_rejected():
    bad = {**ENDS_IN_AB, "transitions": {"p": {"a": ["nowhere"]}}}
    with pytest.raises(ValueError):
        GRADER.validate(bad)


def test_alphabet_mismatch_is_rejected():
    other = {**ENDS_IN_AB, "input_symbols": ["a", "b", "c"]}
    with pytest.raises(ValueError):
        GRADER.grade(other, ENDS_IN_AB)


def test_grade_endpoint_for_seeded_nfa_exercise(client):
    third_last_a_missing_b = {
        "states": ["q0", "q1", "q2", "q3"],
        "input_symbols": ["a", "b"],
        "transitions": {
            "q0": {"a": ["q0", "q1"], "b": ["q0"]},
            "q1": {"a": ["q2"], "b": ["q2"]},
            "q2": {"a": ["q3"]},
        },
        "initial_state": "q0",
        "final_states": ["q3"],
    }
    response = client.post(
        "/grade",
        json={"exercise_id": "third-last-a", "submission": third_last_a_missing_b},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["equivalent"] is False
    assert body["counterexample"] == "aab"
    assert 0.0 < body["grade"] < 1.0
