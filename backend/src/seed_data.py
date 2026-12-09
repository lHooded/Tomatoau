"""Starter exercises inserted by migrations (001: DFAs, 002: NFA) and used as test data.
"""

from typing import Any

STARTER_EXERCISES: list[dict[str, Any]] = [
    {
        "id": "ends-in-b",
        "title": "Strings ending in b",
        "prompt": (
            "Construct a DFA over Σ = {a, b} that accepts all strings "
            "ending in b. The empty string is rejected."
        ),
        "exercise_type": "dfa",
        "visible_to_students": True,
        "max_score": 1.0,
        "solution": {
            "states": ["q0", "q1"],
            "input_symbols": ["a", "b"],
            "transitions": {
                "q0": {"a": "q0", "b": "q1"},
                "q1": {"a": "q0", "b": "q1"},
            },
            "initial_state": "q0",
            "final_states": ["q1"],
        },
    },
    {
        "id": "even-a",
        "title": "Even number of a's",
        "prompt": (
            "Construct a DFA over Σ = {a, b} that accepts all strings "
            "containing an even number of a's (including zero a's). "
            "The empty string is accepted."
        ),
        "exercise_type": "dfa",
        "visible_to_students": True,
        "max_score": 1.0,
        "solution": {
            "states": ["q0", "q1"],
            "input_symbols": ["a", "b"],
            "transitions": {
                "q0": {"a": "q1", "b": "q0"},
                "q1": {"a": "q0", "b": "q1"},
            },
            "initial_state": "q0",
            "final_states": ["q0"],
        },
    },
    {
        "id": "no-two-consecutive-a",
        "title": "No two consecutive a's",
        "prompt": (
            "Construct a DFA over Σ = {a, b} that accepts all strings that "
            "do not contain two consecutive a's. The empty string is accepted."
        ),
        "exercise_type": "dfa",
        "visible_to_students": True,
        "max_score": 1.0,
        "solution": {
            "states": ["q0", "q1", "q2"],
            "input_symbols": ["a", "b"],
            "transitions": {
                "q0": {"a": "q1", "b": "q0"},
                "q1": {"a": "q2", "b": "q0"},
                "q2": {"a": "q2", "b": "q2"},
            },
            "initial_state": "q0",
            "final_states": ["q0", "q1"],
        },
    },
]


# Added in migration 002 when NFA support was added.
NFA_STARTER_EXERCISES: list[dict[str, Any]] = [
    {
        "id": "third-last-a",
        "title": "Third symbol from the end is a",
        "prompt": (
            "Construct an NFA over Σ = {a, b} that accepts all strings whose "
            "third symbol from the end is a. Strings shorter than three symbols "
            "are rejected."
        ),
        "exercise_type": "nfa",
        "visible_to_students": True,
        "max_score": 1.0,
        "solution": {
            "states": ["q0", "q1", "q2", "q3"],
            "input_symbols": ["a", "b"],
            "transitions": {
                "q0": {"a": ["q0", "q1"], "b": ["q0"]},
                "q1": {"a": ["q2"], "b": ["q2"]},
                "q2": {"a": ["q3"], "b": ["q3"]},
            },
            "initial_state": "q0",
            "final_states": ["q3"],
        },
    },
]
