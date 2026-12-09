"""Finite automata JSON schemas, shared between submissions and stored solutions."""

from pydantic import BaseModel, field_validator


def _single_char_symbols(symbols: list[str]) -> list[str]:
    for sym in symbols:
        if len(sym) != 1:
            raise ValueError(
                f"Alphabet symbols must be single characters; got {sym!r}."
            )
    return symbols


class DFASchema(BaseModel):
    states: list[str]
    input_symbols: list[str]
    transitions: dict[str, dict[str, str]]
    initial_state: str
    final_states: list[str]

    check_symbols = field_validator("input_symbols")(_single_char_symbols)


class NFASchema(BaseModel):
    """A version of `DFASchema` where each symbol is associated with a list of target
    states, and missing transitions are allowed. The empty-string symbol ("") is an
    epsilon-transition.
    """

    states: list[str]
    input_symbols: list[str]
    transitions: dict[str, dict[str, list[str]]]
    initial_state: str
    final_states: list[str]

    check_symbols = field_validator("input_symbols")(_single_char_symbols)
