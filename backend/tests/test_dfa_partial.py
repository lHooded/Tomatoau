"""Partial grading metrics and edge cases, not dependent on database."""

import pytest
from automata.fa.dfa import DFA

from src.grading import DFAGrader
from src.grading.dfa import _density_difference, _dfa_edit_distance


ALPHABET = frozenset("ab")


def test_density_averages_each_length_and_includes_epsilon():
    solution = DFA.universal_language(ALPHABET)
    nonempty = solution - DFA.from_finite_language(ALPHABET, {""})
    assert _density_difference(nonempty, solution) == pytest.approx(1 / 3)


def test_density_uses_solution_count_rather_than_all_strings():
    solution = DFA.from_suffix(ALPHABET, "a")
    assert _density_difference(DFA.empty_language(ALPHABET), solution) == pytest.approx(
        4 / 5
    )


def test_density_handles_oscillation_and_zero_denominators():
    all_words = DFA.universal_language(ALPHABET)
    even = DFA.count_mod(ALPHABET, 2)
    assert _density_difference(even, all_words) == pytest.approx(1 / 3)
    assert _density_difference(all_words, DFA.empty_language(ALPHABET)) == 2.0


def test_density_is_zero_when_mistake_is_beyond_the_length_window():
    solution = DFA.universal_language(ALPHABET)
    submission = solution - DFA.from_finite_language(ALPHABET, {"aaaaa"})
    assert _density_difference(submission, solution) == 0.0


def test_equivalent_nonminimal_solutions_get_same_grade():
    solution = DFA.from_suffix(ALPHABET, "a")
    redundant = DFA(
        states={0, 1, 2},
        input_symbols=ALPHABET,
        transitions={
            0: {"a": 1, "b": 0},
            1: {"a": 2, "b": 0},
            2: {"a": 2, "b": 0},
        },
        initial_state=0,
        final_states={1, 2},
    )
    submission = DFA.from_suffix(ALPHABET, "b")
    grader = DFAGrader()
    assert grader.partial_grade(submission, redundant) == grader.partial_grade(
        submission, solution
    )
    assert grader.partial_grade(redundant, solution) == 1.0


def test_dfa_final_toggle_and_transition_redirection():
    solution = DFA(
        states={0, 1},
        input_symbols=ALPHABET,
        transitions={0: {"a": 1, "b": 0}, 1: {"a": 1, "b": 0}},
        initial_state=0,
        final_states={1},
    )
    wrong_final = DFA(**{**solution.input_parameters, "final_states": {0, 1}})
    wrong_edge = DFA(
        **{
            **solution.input_parameters,
            "transitions": {0: {"a": 0, "b": 0}, 1: {"a": 1, "b": 0}},
        }
    )
    assert _dfa_edit_distance(wrong_final, solution) == pytest.approx(1 / 6)
    # The unreachable final state and the cheap repair would be discarded by
    # minimisation.
    assert _dfa_edit_distance(wrong_edge, solution) == pytest.approx(1 / 6)
    result = DFAGrader().grade(wrong_edge, solution)
    assert result.equivalent is False
    assert result.grade == pytest.approx(0.6288888888888889)


def test_dfa_repair_can_insert_a_state_and_respects_budget():
    symbols = frozenset("a")
    submission = DFA.universal_language(symbols)
    solution = DFA.from_finite_language(symbols, {""}).to_complete()
    assert _dfa_edit_distance(submission, solution) == pytest.approx(2 / 4)
    assert _dfa_edit_distance(submission, solution, max_edits=1) is None
    assert _dfa_edit_distance(submission, solution, max_candidates=1) is None


def test_partial_grade_stays_below_one_if_density_window_misses_error():
    solution = DFA.empty_language(ALPHABET)
    submission = DFA.from_finite_language(ALPHABET, {"aaaaa"})
    result = DFAGrader().grade(submission, solution)
    assert result.equivalent is False
    assert result.grade is not None and 0 <= result.grade < 1
    assert result.counterexample == "aaaaa"


def test_partial_grade_empty_alphabet_and_mismatched_alphabets():
    all_words = DFA.universal_language(frozenset())
    no_words = DFA.empty_language(frozenset())
    assert 0 <= DFAGrader().partial_grade(all_words, no_words) < 1
    with pytest.raises(ValueError, match="Alphabet mismatch"):
        DFAGrader().partial_grade(all_words, DFA.empty_language(ALPHABET))


def test_quadratic_scaling_and_best_metric(monkeypatch):
    import src.grading.dfa as grading

    monkeypatch.setattr(grading, "_density_difference", lambda *_: 0.5)
    monkeypatch.setattr(grading, "_dfa_edit_distance", lambda *_: 0.25)
    monkeypatch.setattr(grading, "mosel_distance", lambda *_: 0.75)
    grader = DFAGrader(scaling_constants=(0.0, 0.5, 0.0))
    result = grader.partial_grade(
        DFA.empty_language(ALPHABET), DFA.universal_language(ALPHABET)
    )
    assert result == pytest.approx(0.9375)


@pytest.mark.parametrize(
    "deductions, expected",
    [
        ((0.5, None, None), 0.4375),
        ((None, 0.25, None), 0.4225),
        ((None, None, 0.25), 0.5925025),
        ((0.5, 0.25, 0.25), 0.5925025),
        ((0.75, 0.25, None), 0.4225),
        ((1.5, None, None), 0.0),
    ],
)
def test_automata_tutor_default_scaling(monkeypatch, deductions, expected):
    import src.grading.dfa as grading

    density, edits, mosel = deductions
    monkeypatch.setattr(grading, "_density_difference", lambda *_: density)
    monkeypatch.setattr(grading, "_dfa_edit_distance", lambda *_: edits)
    monkeypatch.setattr(grading, "mosel_distance", lambda *_: mosel)
    result = DFAGrader().partial_grade(
        DFA.empty_language(ALPHABET), DFA.universal_language(ALPHABET)
    )
    assert result == pytest.approx(expected)


def test_density_saturation_preserves_custom_zero_constant(monkeypatch):
    import src.grading.dfa as grading

    # The 0.5 input multiplier means raw densities greater than 1 must not be clipped to
    # 1. In this case, E(0..4) = 0, 2, 4, 8, 16, so saturation at 2 earns no credit.
    solution = DFA.from_finite_language(ALPHABET, {""}).to_complete()
    submission = DFA.universal_language(ALPHABET)
    assert _density_difference(submission, solution) == 2.0
    monkeypatch.setattr(grading, "_dfa_edit_distance", lambda *_: None)
    monkeypatch.setattr(grading, "mosel_distance", lambda *_: None)
    assert (
        DFAGrader(scaling_constants=(0, 0, 0)).partial_grade(submission, solution)
        == 0.0
    )


@pytest.mark.parametrize(
    "constants", [(0,), (0, 0), (0, -1, 0), (0, 0, float("nan")), (0, 0, float("inf"))]
)
def test_invalid_scaling_constants(constants):
    with pytest.raises(ValueError, match="scaling constants"):
        DFAGrader(scaling_constants=constants)
