# Backend

This is the FastAPI service that owns the database and performs all grading. The
[repository README](../README.md) file explains how to set up the environment, but the
layout and conventions are documented here.

## Layout

| Path | Purpose |
| ---- | ------- |
| `src/main.py` | App assembly: middleware, routers, health/meta endpoints |
| `src/student/` | Student-facing routes (list exercises, grade, restore latest attempt) |
| `src/teacher/` | Teacher routes (create/edit exercises, review submissions, marks) |
| `src/auth/` | Passwordless sign-in: one-time codes by email, session cookies |
| `src/grading/` | The grading engine. One `Grader` per exercise type (`dfa`, `nfa`, `stub`) |
| `src/models.py` | Database tables (SQLModel) |
| `src/api_schemas.py` | Response models; the source of the OpenAPI schema |
| `alembic/` | Database migrations, applied automatically on startup |
| `tests/` | Pytest suite (runs against a separate `automata_test` database) |

## Adding an exercise type

1. Create a subclass of `Grader` in `src/grading/`, and register it in `GRADERS` in
   `src/grading/__init__.py`.
2. Write the matching editor module in `frontend/src/lib/models/` and register it in
   `MODELS`.

A test (`tests/test_model_extensibility.py`) will fail if the two registries don't
match. The `stub` type provides a minimal worked example of the whole process.

## DFA partial grading

Incorrect DFA attempts are given a normalised score in `[0, 1)` using three metrics from
Alur et al., [*Automated Grading of DFA Constructions*, full
version](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/12/ijcai13-grading-full.pdf)
(IJCAI 2013):

- Density difference: average the ratio of misclassified strings to `max(number accepted
  by the solution, 1)` at each length from 0 to `2k`, where `k` is the number of states
  in the minimal solution DFA.
- Edit distance of DFA: a breadth-first search for an equivalent DFA using redirection
  of transitions, toggling of final states and insertion of a disconnected state with
  self-loops. Number of edits divided by the number of states and transitions of the
  minimal target. The submitted DFA is kept intact during this search.
- MOSEL tree edit distance: synthesise exactly equivalent descriptions in a bounded
  predicate fragment, then divide their ordered tree edit distance by the solution
  description's node count. Use the best pair of retained shortest descriptions. If
  either language cannot be described, skip this metric.

Scaling is done using the constants and multipliers from [`DFAGrading.cs`, metrics
scaling
region](https://github.com/AutomataTutor/automatatutor-backend/blob/7182614a92af8464294e2b443aa6f194a988c2d6/AutomataPDL/DFA/DFAGrading.cs)
in the public pre-V3 Automata Tutor backend (credit to the Automata Tutor project). For
raw deduction `v`:

| Metric | Scaled deduction |
| --- | --- |
| Density | `(1 + 0.5 * v)^2 - 1` |
| DFA edit | `(1.03 + v)^2 - 1.03^2` |
| MOSEL | `0.9 * (1.005 + v)^2 - 1.005^2` |

Subtract the scaled deductions from 1 and clamp to `[0, 1]`; take the maximum score.
`DFAGrader(scaling_constants=(density, dfa, mosel))` can override the three `c` values;
their default values are `(1.0, 1.03, 1.005)`. Density has a fixed input multiplier of
0.5, and MOSEL has a fixed output multiplier of 0.9, applied before subtracting `c^2`
(as in the attributed source). These values have not been fitted to the grading data
from this project and do not imply parity with the experimental grades in the paper or
live V3.

### NFAs

`NFAGrader` (`src/grading/nfa.py`) determinises the automata using the subset
construction. Then it runs `DFAGrader` on the determinised automata. All but DFA edit
distance only depend on the languages of the automata. DFA edit distance is not
calculated as it measures changes to the automaton of the student. Edits to the
determinised automaton are not the same as edits to the original NFA. So NFA attempts
are only scored by density and MOSEL (preliminary; an NFA edit distance is left for
future work). The JSON representation of NFAs is similar to the one for DFAs, except
that each symbol is mapped to a list of target states. Also, transitions are allowed to
be missing and the empty string symbol `""` is used for ε.

### Comparison with Automata Tutor

This public [Automata Tutor
backend](https://github.com/AutomataTutor/automatatutor-backend/tree/7182614a92af8464294e2b443aa6f194a988c2d6)
existed before V3. It is not a verified copy of the current V3 deployment. In
particular, the [grading
code](https://github.com/AutomataTutor/automatatutor-backend/blob/7182614a92af8464294e2b443aa6f194a988c2d6/AutomataPDL/DFA/DFAGrading.cs)
and [density
code](https://github.com/AutomataTutor/automatatutor-backend/blob/7182614a92af8464294e2b443aa6f194a988c2d6/AutomataPDL/DFA/DFADensity.cs)
differ from the paper. We follow the paper for the metrics and only adopt the scaling
expressions from that backend:

| Detail | This implementation | Public pre-V3 backend |
| --- | --- | --- |
| Density lengths | `0..2k` | `0..min(13, 3k)` |
| Density denominator | `max(accepted, 1)` | Smaller of accepted/rejected counts, or 1 if zero; skip lengths with zero base and zero errors |
| DFA edit normalisation | `k + transitions` | `(k + 1) * alphabet_size` |
| Scaling | All three constants and scaling expressions from the pre-V3 backend; configurable `c` values | Metric-specific constants 1, 1.03, 1.005 with density multiplier 0.5 and MOSEL multiplier 0.9 |
| Simpler-language penalty | None in the formal metric | Add `0.2 * sqrt(max(0, k - attempt_states) / k)` to density and MOSEL deductions |
| Grade output | Continuous normalised float, strictly below 1 if incorrect | Rounded integer points; deduct a point if an incorrect answer rounds to full marks |

The [extended V3 paper](https://arxiv.org/html/2005.01419) describes the expanded system
and new exercise types, but not the formulas for the revised DFA-based grading. The
website's [news page](https://automata-tutor.live-lab.fi.muni.cz/news) says the
repository would be open-sourced on 30 September 2025, with the repository link still to
be announced (checked 22 October 2026).

### Search limits

A DFA edit search is limited to 3 edits and 2000 candidate automata to ensure that the
request finishes in reasonable time. All candidate automata are verified by DFA
equivalence before being used for grading.

The current MOSEL implementation is a bounded fragment, not the complete MOSEL solver.
It supports alphabets with a maximum of 4 symbols. Prefix or suffix words have length 1
or 2. Overlapping substring and length counts can be compared with 0, 1, 2 or 3, and
those counts can also be checked modulo 2 or 3. Constraints on symbols of words can be
given for positions modulo 2 or 3. In synthesis we consider atoms, negated atoms and
conjunctions/disjunctions of two atoms. Up to eight shortest descriptions are retained
during search. At most 10,000 binary candidates matching the samples are checked for
exact equivalence. Samples of length up to 4 are used to prune candidate descriptions
during search, but cannot prove equivalence. The tree metric implemented here only
allows ordered edits at unit cost, not general matching of commutative operands.

Exhausted edit and MOSEL searches contribute no score. Density is still available. The
finite window of lengths considered by density may miss errors that are longer than the
window, or over-reward languages that are too simple. Exact equivalence is required to
get full marks (`1.0`). Scores are returned by `/grade` and stored with signed-in
attempts, and teacher marks are unchanged. The feedback interface displays `Partial
grade:`.

## API types for the frontend

The frontend is typed with TypeScript. API types for the frontend are generated from the
OpenAPI schema for this service. After modifying response models, you need to regenerate
the API types:

```bash
cd ../frontend
npm run gen:api
```

## Development

```bash
uv sync --group dev
uv run pytest          # needs Postgres + automata_test database
uv run pytest --noconftest tests/test_dfa_partial.py tests/test_mosel.py \
  tests/test_nfa_grader.py -k 'not endpoint'   # grading only, no database
uv run ruff check .
uv run ruff format .
```
