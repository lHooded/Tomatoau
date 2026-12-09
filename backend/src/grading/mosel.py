"""This implements a fragment of bounded MOSEL synthesis and ordered tree edit distance, as
described in Alur et al. sections 2 and 3. It is not general quantified MSO, but it
covers the fragment illustrated in the paper. All synthesised descriptions are checked
for DFA equivalence. The examples are only used to prune the search. If a description
cannot be found, this metric is disabled and only density and DFA edit grading are
available.
"""

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from operator import eq, ge, gt, le, lt, ne

from automata.fa.dfa import DFA


@dataclass(frozen=True)
class _Tree:
    label: str
    children: tuple["_Tree", ...] = ()

    @property
    def size(self) -> int:
        return 1 + sum(child.size for child in self.children)


def _node(label: str, *children: _Tree) -> _Tree:
    return _Tree(label, children)


def _tree_distance(left: _Tree, right: _Tree) -> int:
    """Ordered tree edits have unit cost (deleting a node promotes its children)."""

    @lru_cache(maxsize=None)
    def forests(a: tuple[_Tree, ...], b: tuple[_Tree, ...]) -> int:
        if not a or not b:
            return sum(tree.size for tree in a + b)
        x, y = a[0], b[0]
        return min(
            1 + forests(x.children + a[1:], b),
            1 + forests(a, y.children + b[1:]),
            (x.label != y.label)
            + forests(x.children, y.children)
            + forests(a[1:], b[1:]),
        )

    return forests((left,), (right,))


_COMPARISONS = {"=": eq, "!=": ne, ">=": ge, ">": gt, "<=": le, "<": lt}


def _count_dfa(
    symbols: frozenset[str], word: str, comparison: str, number: int, modulus: int = 0
) -> DFA:
    """Build a DFA to count overlapping occurrences of word; an empty word denotes |all|
    (input length).
    """
    prefixes = range(max(1, len(word)))
    counts = range(modulus or number + 2)
    steps = {}
    for prefix in prefixes:
        for symbol in sorted(symbols):
            text = word[:prefix] + symbol
            hit = not word or text.endswith(word)
            suffix = max((i for i in prefixes if text.endswith(word[:i])), default=0)
            steps[prefix, symbol] = suffix, int(hit)
    transitions = {}
    for prefix, count in product(prefixes, counts):
        row = {}
        for symbol in sorted(symbols):
            suffix, hit = steps[prefix, symbol]
            next_count = (
                (count + hit) % modulus if modulus else min(number + 1, count + hit)
            )
            row[symbol] = (suffix, next_count)
        transitions[prefix, count] = row
    return DFA(
        states=set(transitions),
        input_symbols=symbols,
        transitions=transitions,
        initial_state=(0, 0),
        final_states={
            state for state in transitions if _COMPARISONS[comparison](state[1], number)
        },
    )


def _position_dfa(
    symbols: frozenset[str], symbol: str, modulus: int, remainder: int
) -> DFA:
    """symbol@{x | |psLe x| % modulus = remainder}, using one-based positions."""
    trap = modulus
    return DFA(
        states=set(range(modulus + 1)),
        input_symbols=symbols,
        transitions={
            state: {
                char: (
                    trap
                    if state == trap
                    or ((state + 1) % modulus == remainder and char != symbol)
                    else (state + 1) % modulus
                )
                for char in sorted(symbols)
            }
            for state in range(modulus + 1)
        },
        initial_state=0,
        final_states=set(range(modulus)),
    )


@lru_cache(maxsize=8)
def _atoms(symbols: frozenset[str]) -> tuple[tuple[_Tree, DFA], ...]:
    """The set of atomic predicates is finite and shared between requests against the
    same alphabet.
    """
    atoms = [
        (_node("false"), DFA.empty_language(symbols)),
        (_node("true"), DFA.universal_language(symbols)),
    ]
    # Don't create an unbounded predicate set for exceptionally large alphabets.
    if len(symbols) > 4:
        return tuple(atoms)
    words = [
        "".join(chars)
        for length in (1, 2)
        for chars in product(sorted(symbols), repeat=length)
    ]
    for word in words:
        for name, constructor in (
            ("begWt", DFA.from_prefix),
            ("endWt", DFA.from_suffix),
        ):
            atoms.append((_node(name, _node(word)), constructor(symbols, word)))
    for word in ["", *words]:
        term = _node("indOf", _node(word)) if word else _node("all")
        for number in range(4):
            for comparison in _COMPARISONS:
                atoms.append(
                    (
                        _node(comparison, term, _node(str(number))),
                        _count_dfa(symbols, word, comparison, number),
                    )
                )
        for modulus in (2, 3):
            for remainder in range(modulus):
                for comparison in ("=", "!="):
                    atoms.append(
                        (
                            _node(
                                comparison,
                                _node("%", term, _node(str(modulus))),
                                _node(str(remainder)),
                            ),
                            _count_dfa(symbols, word, comparison, remainder, modulus),
                        )
                    )
    for symbol in sorted(symbols):
        for modulus in (2, 3):
            for remainder in range(modulus):
                atoms.append(
                    (
                        _node(
                            "@",
                            _node(symbol),
                            _node(
                                "=",
                                _node(
                                    "%", _node("psLe", _node("x")), _node(str(modulus))
                                ),
                                _node(str(remainder)),
                            ),
                        ),
                        _position_dfa(symbols, symbol, modulus, remainder),
                    )
                )
    return tuple(sorted(atoms, key=lambda atom: (atom[0].size, repr(atom[0]))))


def _synthesise(
    target: DFA, atoms: tuple, *, max_candidates: int = 10000
) -> tuple[_Tree, ...]:
    """Enumerate predicates, negations of predicates, conjunctions and disjunctions. Two
    predicates are sufficient to cover all six descriptions in section 2.2. Using
    samples is a fast way to rule out candidates for a description, but only checking
    equivalence can accept a formula.
    """
    if len(target.input_symbols) > 4:
        return ()
    symbols = sorted(target.input_symbols)
    examples = [
        "".join(chars)
        for length in range(5)
        for chars in product(symbols, repeat=length)
    ]
    mask = (1 << len(examples)) - 1

    def signature(dfa: DFA) -> int:
        return sum(1 << i for i, word in enumerate(examples) if dfa.accepts_input(word))

    wanted = signature(target)
    signed = [(tree, dfa, signature(dfa)) for tree, dfa in atoms]
    candidates = 0
    descriptions = []

    def remember(tree: _Tree) -> None:
        # We want to retain several shortest descriptions (full paper, §3.1), but we
        # don't want to reward redundant expansions such as φ and true.
        if descriptions and tree.size < descriptions[0].size:
            descriptions.clear()
        if not descriptions or tree.size == descriptions[0].size:
            if len(descriptions) < 8:
                descriptions.append(tree)

    for tree, dfa, bits in signed:
        if bits == wanted and dfa == target:
            remember(tree)
    for tree, dfa, bits in signed:
        if bits ^ mask == wanted and dfa.complement() == target:
            remember(_node("not", tree))
    # We want smaller trees first. However, we shouldn't just merge predicates that have
    # the same value on our examples: two predicates could still have different values
    # on longer inputs.
    pairs = sorted(
        ((i, j) for i in range(len(signed)) for j in range(i, len(signed))),
        key=lambda pair: signed[pair[0]][0].size + signed[pair[1]][0].size,
    )
    for i, j in pairs:
        left, a, bits_a = signed[i]
        right, b, bits_b = signed[j]
        if descriptions and 1 + left.size + right.size > descriptions[0].size:
            break
        for operator, bits in (("and", bits_a & bits_b), ("or", bits_a | bits_b)):
            if bits != wanted:
                continue
            if candidates >= max_candidates:
                return tuple(descriptions)
            candidates += 1
            dfa = a.intersection(b) if operator == "and" else a.union(b)
            if dfa == target:
                remember(_node(operator, left, right))
    return tuple(descriptions)


def mosel_distance(submission: DFA, solution: DFA) -> float | None:
    """WTED: tree edits over the number of nodes in the solution description (3.1)."""
    atoms = _atoms(frozenset(solution.input_symbols))
    target = _synthesise(solution, atoms)
    if not target:
        return None
    attempt = _synthesise(submission, atoms)
    if not attempt:
        return None
    return min(_tree_distance(a, b) / b.size for a in attempt for b in target)
