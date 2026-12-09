"""DFA equivalence, counterexamples and partial grading (Alur et al., 2013)"""

from collections import deque
from math import isfinite, nextafter
from typing import Any

from automata.fa.dfa import DFA

from src.grading.base import Grader
from src.grading.mosel import mosel_distance
from src.grading.validation import validate_alphabets
from src.schemas import DFASchema


def parse_dfa(obj: Any) -> DFA:
    """Takes a JSON-style dict and builds an automata-lib DFA or passes one through
    unchanged. The DFA must be complete, i.e. for all states there must be a transition
    for all symbols in the alphabet.
    """
    if isinstance(obj, DFA):
        return obj
    if isinstance(obj, dict):
        try:
            states = set(obj.get("states", []))
            input_symbols = set(obj.get("input_symbols", []))
            final_states = set(obj.get("final_states", []))
            initial_state = obj.get("initial_state")
            transitions = obj.get("transitions", {})

            # Convert transition keys and targets to strings, and reject anything not a
            # mapping of symbol -> target state.
            formatted_transitions = {}
            for state, state_transitions in transitions.items():
                if isinstance(state_transitions, dict):
                    formatted_transitions[state] = {
                        str(sym): str(target)
                        for sym, target in state_transitions.items()
                    }
                else:
                    raise ValueError(
                        f"Transitions for state '{state}' must be a dictionary."
                    )

            return DFA(
                states=states,
                input_symbols=input_symbols,
                transitions=formatted_transitions,
                initial_state=initial_state,
                final_states=final_states,
                allow_partial=False,
            )
        except Exception as e:
            raise ValueError(f"Failed to parse DFA from dictionary: {e}") from e

    raise ValueError(f"Unsupported DFA format: {type(obj)}")


class DFAGrader(Grader):
    """Grades DFA submissions. Subclasses for other finite automata (e.g. NFAGrader)
    override to_dfa and validate, and reuse everything else.
    """

    # We can repair the student's DFA using DFA edit distance (section 3.2), but only
    # when the submission is actually a DFA.
    use_edit_distance = True

    def __init__(
        self, *, scaling_constants: tuple[float, float, float] = (1.0, 1.03, 1.005)
    ) -> None:
        # Defaults from Automata Tutor's pre-V3 DFAGrading.cs, in density,
        # DFA-edit, MOSEL order. See the pinned source attribution in backend/README.md.
        if len(scaling_constants) != 3 or any(
            not isfinite(c) or c < 0 for c in scaling_constants
        ):
            raise ValueError("Expected three finite, nonnegative scaling constants.")
        self.scaling_constants = scaling_constants

    def to_dfa(self, obj: Any) -> DFA:
        """Convert a submission/solution to an automata-lib DFA."""
        return parse_dfa(obj)

    def validate(self, obj: dict[str, Any]) -> None:
        # The schema validates the JSON structure and single-character alphabet symbols.
        # Then parse_dfa validates the DFA is well formed (e.g. complete transitions and
        # known states).
        DFASchema.model_validate(obj)
        parse_dfa(obj)

    def check_equivalence(self, submission: Any, solution: Any) -> bool:
        """Returns True if submission accepts exactly the same language as solution."""
        sub_dfa = self.to_dfa(submission)
        sol_dfa = self.to_dfa(solution)
        validate_alphabets(sub_dfa, sol_dfa)
        return sub_dfa == sol_dfa

    def find_counterexample(self, submission: Any, solution: Any) -> str | None:
        """Return a shortest string that one DFA accepts and the other rejects, or None if
        the two are equivalent. If there are multiple shortest strings, return the
        alphabetically first so the same pair of DFAs always returns
        the same string. This builds the symmetric difference DFA (which accepts exactly
        the strings that the two DFAs disagree on) and then searches it with BFS for a
        shortest accepted string.
        """
        sub_dfa = self.to_dfa(submission)
        sol_dfa = self.to_dfa(solution)
        validate_alphabets(sub_dfa, sol_dfa)

        if sub_dfa == sol_dfa:
            return None

        sub_complete = sub_dfa.to_complete()
        sol_complete = sol_dfa.to_complete()

        diff_dfa = sub_complete.symmetric_difference(sol_complete)

        # Run BFS to find the shortest word accepted by diff_dfa.
        if diff_dfa.initial_state in diff_dfa.final_states:
            return ""

        queue = deque([(diff_dfa.initial_state, "")])
        visited = {diff_dfa.initial_state}

        while queue:
            state, path = queue.popleft()
            if state in diff_dfa.transitions:
                for symbol in sorted(diff_dfa.transitions[state]):
                    next_state = diff_dfa.transitions[state][symbol]
                    if next_state not in visited:
                        visited.add(next_state)
                        if next_state in diff_dfa.final_states:
                            return path + symbol
                        queue.append((next_state, path + symbol))

        return None

    def partial_grade(self, submission: Any, solution: Any) -> float:
        """Uses the best of the density metric, DFA edits and MOSEL tree edits (Section 3).
        The syntactic searches are bounded and an exhausted search contributes no score.
        See backend/README.md for the supported MOSEL fragment and search limits. Exact
        equivalence gets a score of 1.0.
        """
        sub_dfa = self.to_dfa(submission).to_complete()
        sol_dfa = self.to_dfa(solution).to_complete()
        validate_alphabets(sub_dfa, sol_dfa)
        if sub_dfa == sol_dfa:
            return 1.0

        target = sol_dfa.minify()
        deductions = (
            _density_difference(sub_dfa, target),
            _dfa_edit_distance(sub_dfa, target) if self.use_edit_distance else None,
            mosel_distance(sub_dfa, target),
        )
        scores = [0.0]
        # Scaling constants and multipliers from Automata Tutor, DFAGrading.cs:
        # https://github.com/AutomataTutor/automatatutor-backend/blob/7182614a92af8464294e2b443aa6f194a988c2d6/AutomataPDL/DFA/DFAGrading.cs
        for deduction, constant, input_weight, output_weight in zip(
            deductions, self.scaling_constants, (0.5, 1.0, 1.0), (1.0, 1.0, 0.9)
        ):
            if deduction is not None:
                value = max(0.0, deduction) * input_weight
                scaled = output_weight * (value + constant) ** 2 - constant**2
                scores.append(max(0.0, 1.0 - scaled))
        return min(nextafter(1.0, 0.0), max(scores))


def _density_difference(submission: DFA, solution: DFA) -> float:
    """A-DEN-DIF: average E(n) over n = 0, ..., 2k (§3.3). solution must be minimal. Count
    words using dynamic programming in automata-lib, rather than enumerating
    exponentially many input strings.
    """
    difference = submission.symmetric_difference(solution)
    lengths = 2 * len(solution.states) + 1
    total = 0.0
    for length in range(lengths):
        wrong = difference.count_words_of_length(length)
        correct = max(solution.count_words_of_length(length), 1)
        # Since density has an input multiplier of 0.5, an average of 2 or more means
        # zero credit for any nonnegative c. Saturate to avoid floating point division.
        if wrong >= 2 * lengths * correct:
            return 2.0
        total += wrong / correct
        if total >= 2 * lengths:
            return 2.0
    return total / lengths


def _dfa_edit_distance(
    submission: DFA, solution: DFA, *, max_edits: int = 3, max_candidates: int = 2000
) -> float | None:
    """Shortest repair found by BFS, divided by target states + edges (§3.2).

    Keep the submission's structure: minimising it could erase a cheap repair.
    Every candidate is checked for language equivalence, not graph isomorphism.
    None means the search budget was exhausted, not that no repair exists.
    """
    symbols = sorted(submission.input_symbols)
    states = [submission.initial_state]
    seen_states = set(states)
    for state in states:
        for symbol in symbols:
            target = submission.transitions[state][symbol]
            if target not in seen_states:
                seen_states.add(target)
                states.append(target)
    states.extend(sorted(submission.states - seen_states, key=repr))
    indices = {state: index for index, state in enumerate(states)}
    edges = tuple(
        tuple(indices[submission.transitions[state][symbol]] for symbol in symbols)
        for state in states
    )
    finals = frozenset(indices[state] for state in submission.final_states)
    queue = deque([((edges, finals), 0)])
    visited = {(edges, finals)}
    checked = 0
    denominator = len(solution.states) * (1 + len(symbols))

    while queue:
        (edges, finals), distance = queue.popleft()
        if checked >= max_candidates:
            return None
        checked += 1
        candidate = DFA(
            states=set(range(len(edges))),
            input_symbols=submission.input_symbols,
            transitions={
                state: dict(zip(symbols, row)) for state, row in enumerate(edges)
            },
            initial_state=0,
            final_states=finals,
        )
        if candidate == solution:
            return distance / denominator
        if distance == max_edits or len(visited) >= max_candidates:
            continue
        for repair in _dfa_edits(edges, finals):
            if repair not in visited:
                # Bound the number of equivalence checks as well as memory.
                if len(visited) >= max_candidates:
                    break
                visited.add(repair)
                queue.append((repair, distance + 1))
    return None


def _dfa_edits(edges: tuple, finals: frozenset):
    """The three unit cost edits in section 3.2. The initial state remains fixed."""
    for state in range(len(edges)):
        yield edges, finals ^ {state}
    for state, row in enumerate(edges):
        for index, target in enumerate(row):
            for replacement in range(len(edges)):
                if replacement != target:
                    new_row = row[:index] + (replacement,) + row[index + 1 :]
                    yield edges[:state] + (new_row,) + edges[state + 1 :], finals
    # Add a new disconnected non-final state, which loops on itself on all symbols.
    yield edges + ((len(edges),) * len(edges[0]),), finals
