"""For grading NFAs we determinise them with the subset construction and grade as a DFA.
For equivalence, shortest counterexample, density difference, and MOSEL it is sufficient
to work with the language, and so they are implemented as they were in DFAGrader. We
ignore DFA edit distance, because it measures edits to the student's own automaton.
Edits to a determinised NFA are not edits the student made or could make.
"""

from typing import Any

from automata.fa.dfa import DFA
from automata.fa.nfa import NFA

from src.grading.dfa import DFAGrader
from src.schemas import NFASchema


def parse_nfa(obj: Any) -> NFA:
    """Create an automata-lib NFA from a JSON-like dict (or pass one through)."""
    if isinstance(obj, NFA):
        return obj
    if not isinstance(obj, dict):
        raise ValueError(f"Unsupported NFA format: {type(obj)}")
    try:
        transitions = {
            str(state): {
                str(sym): {str(t) for t in targets} for sym, targets in row.items()
            }
            for state, row in obj.get("transitions", {}).items()
        }
        states = set(obj.get("states", []))
        for state in states:
            transitions.setdefault(state, {})
        return NFA(
            states=states,
            input_symbols=set(obj.get("input_symbols", [])),
            transitions=transitions,
            initial_state=obj.get("initial_state"),
            final_states=set(obj.get("final_states", [])),
        )
    except Exception as e:
        raise ValueError(f"Failed to parse NFA from dictionary: {e}") from e


class NFAGrader(DFAGrader):
    use_edit_distance = False

    def to_dfa(self, obj: Any) -> DFA:
        return DFA.from_nfa(parse_nfa(obj))

    def validate(self, obj: dict[str, Any]) -> None:
        NFASchema.model_validate(obj)
        parse_nfa(obj)
