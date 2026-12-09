"""Shared DFA payloads for backend tests. The three DFAs here are all related to the seeded
"ends-in-b" exercise: the first is a correct solution, the second is an inequivalent DFA
(accepts everything) and the third is a DFA missing a transition.
"""

CORRECT_ENDS_IN_B = {
    "states": ["s0", "s1"],
    "input_symbols": ["a", "b"],
    "transitions": {
        "s0": {"a": "s0", "b": "s1"},
        "s1": {"a": "s0", "b": "s1"},
    },
    "initial_state": "s0",
    "final_states": ["s1"],
}

WRONG_SIGMA_STAR = {
    "states": ["p0"],
    "input_symbols": ["a", "b"],
    "transitions": {"p0": {"a": "p0", "b": "p0"}},
    "initial_state": "p0",
    "final_states": ["p0"],
}

INCOMPLETE_DFA = {
    "states": ["q0"],
    "input_symbols": ["a", "b"],
    "transitions": {"q0": {"a": "q0"}},
    "initial_state": "q0",
    "final_states": ["q0"],
}
