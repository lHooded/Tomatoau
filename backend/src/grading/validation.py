"""Checks common to the graders for automata problems."""

from typing import Any


def validate_alphabets(submission: Any, solution: Any) -> None:
    """Require submission and solution to use the same alphabet."""
    sub_symbols = getattr(submission, "input_symbols", None)
    sol_symbols = getattr(solution, "input_symbols", None)

    if sub_symbols is None or sol_symbols is None:
        raise ValueError("Provided automata must specify input symbols.")

    if sub_symbols != sol_symbols:
        raise ValueError("Alphabet mismatch between submission and solution.")
