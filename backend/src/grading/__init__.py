"""The grading engine. There is one Grader for each exercise type, which are defined in
GRADERS.
"""

from src.grading.base import Grader, GradingResult
from src.grading.dfa import DFAGrader, parse_dfa
from src.grading.nfa import NFAGrader, parse_nfa
from src.grading.stub import StubGrader

# To add a new exercise type: - Implement a subclass of Grader in its own module,
# register it here and register it in MODELS in frontend/src/lib/models/index.ts (there's
# a test that checks these match)
GRADERS: dict[str, Grader] = {
    "dfa": DFAGrader(),
    "nfa": NFAGrader(),
    "stub": StubGrader(),
}

__all__ = [
    "GRADERS",
    "Grader",
    "GradingResult",
    "DFAGrader",
    "NFAGrader",
    "StubGrader",
    "parse_dfa",
    "parse_nfa",
]
