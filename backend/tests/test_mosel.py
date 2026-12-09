"""These regression tests have been restored with the bounded MOSEL grader."""

from itertools import product

import pytest
from automata.fa.dfa import DFA

from src.grading import DFAGrader
from src.grading.mosel import (
    _atoms,
    _count_dfa,
    _node,
    _position_dfa,
    _synthesise,
    _tree_distance,
    mosel_distance,
)

ALPHABET = frozenset("ab")


def test_ordered_tree_edits_promote_children_and_relabel():
    a, b = _node("a"), _node("b")
    assert _tree_distance(_node("not", a), a) == 1
    assert _tree_distance(_node("and", a, b), _node("or", a, b)) == 1
    assert _tree_distance(_node("and", a, b), _node("and", b, a)) == 2
    assert _tree_distance(_node("p", _node("q", a, b)), _node("p", a, b)) == 1


def test_substring_counts_include_overlapping_occurrences():
    twice = _count_dfa(ALPHABET, "aa", "=", 2)
    assert twice.accepts_input("aaa")
    assert not twice.accepts_input("aa")
    assert not twice.accepts_input("aaaa")


def test_mosel_can_describe_all_six_paper_examples():
    atoms = _atoms(ALPHABET)
    examples = [
        DFA.from_prefix(ALPHABET, "a") & _count_dfa(ALPHABET, "ab", "=", 1, 2),
        _count_dfa(ALPHABET, "a", ">=", 2) | _count_dfa(ALPHABET, "b", ">=", 2),
        _position_dfa(ALPHABET, "a", 2, 1),
        DFA.from_prefix(ALPHABET, "ab") & _count_dfa(ALPHABET, "", "!=", 0, 3),
        _count_dfa(ALPHABET, "ab", "=", 2),
        _count_dfa(ALPHABET, "aa", ">=", 1) & DFA.from_suffix(ALPHABET, "ab"),
    ]
    for example in examples:
        assert _synthesise(example, atoms)


def test_mosel_connective_mistake_matches_paper_example():
    prefix = DFA.from_prefix(ALPHABET, "a")
    odd = _count_dfa(ALPHABET, "ab", "=", 1, 2)
    assert mosel_distance(prefix | odd, prefix & odd) == pytest.approx(1 / 9)
    # This mistake is too big for the repair budget and we get no credit from density.
    # So MOSEL must provide the final, provisionally scaled grade.
    result = DFAGrader().grade(prefix | odd, prefix & odd)
    assert result.equivalent is False
    assert result.grade == pytest.approx(1 - (0.9 * (1.005 + 1 / 9) ** 2 - 1.005**2))


def test_mosel_never_accepts_a_formula_based_only_on_examples():
    # All samples of length <= 4 are rejected, but the language is non-empty.
    long_word = DFA.from_finite_language(ALPHABET, {"aaaaa"})
    fake = ((_node("false"), DFA.empty_language(ALPHABET)),)
    assert _synthesise(long_word, fake) == ()


def test_large_alphabets_skip_mosel_synthesis():
    symbols = frozenset("abcdef")
    target = DFA.from_suffix(symbols, "a")
    assert mosel_distance(DFA.empty_language(symbols), target) is None


def test_mosel_positions_are_one_based_and_vacuously_true_for_epsilon():
    odd_a = _position_dfa(ALPHABET, "a", 2, 1)
    assert odd_a.accepts_input("")
    assert odd_a.accepts_input("aba")
    assert not odd_a.accepts_input("baa")
    assert not odd_a.accepts_input("abb")


def test_count_predicates_agree_with_direct_counts():
    for modulus in (0, 2):
        dfa = _count_dfa(ALPHABET, "aa", "=", 1, modulus)
        for length in range(6):
            for chars in product("ab", repeat=length):
                word = "".join(chars)
                count = sum(word[i : i + 2] == "aa" for i in range(len(word)))
                expected = (count % modulus if modulus else count) == 1
                assert dfa.accepts_input(word) == expected
