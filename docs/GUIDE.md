# Developer guide

This document describes what is here, how it all works together, why some of the choices
were made, and what needs to be done. For how to set this up see the
[root README](../README.md). For how grading works see the
[backend README](../backend/README.md).

## 1. What the project is

This is an open-source alternative to tools such as Automata Tutor for use in courses
such as COMP2022 (USYD) and COMP4141 (UNSW). It is intended to be self-hostable, and has
three goals:

1. Students are able to construct automata and receive immediate accurate feedback.
2. Teachers spend less time on grading, thanks to automatic partial grades.
3. New model types (REs, CFGs, …) are easily added without re-engineering the code base.

## 2. What works today

| Feature | Where |
| --- | --- |
| DFA and NFA exercises (ε-moves, several targets, missing transitions in NFAs) | `frontend/src/lib/fa.ts`, `backend/src/grading/{dfa,nfa}.py` |
| Text editor with line-numbered errors, live Graphviz diagram even while incomplete | `ModelEditor.svelte`, `ModelRender.svelte`, `lib/fa-dot.ts` |
| String tester with step/play animation of the run on the diagram | `TestRunner.svelte` → `ExerciseWorkspace.svelte` → `ModelRender.svelte` |
| Exact equivalence and shortest (shortlex-first) counterexample | `DFAGrader.find_counterexample` |
| Partial grade: density, DFA edit distance (DFAs only) and bounded MOSEL (uncalibrated; NFA partial grading preliminary) | `grading/dfa.py`, `grading/mosel.py`, `grading/nfa.py` |
| Guests can check work without an account; drafts kept in browser storage | `lib/drafts.ts`, `ExerciseWorkspace.svelte` |
| Passwordless email sign-in (OTP), uni email domains only | `backend/src/auth/` |
| Signed-in checks are saved; "restore last submission" | `backend/src/student/router.py` |
| Teachers: create/edit/hide exercises, review latest attempt per student, mark | `backend/src/teacher/router.py`, `frontend/src/routes/teacher/` |

## 3. Architecture

```
Browser (SvelteKit)                         FastAPI                     Postgres
──────────────────                          ───────                     ────────
editor text ──parse (lib/fa.ts)──► JSON ──► POST /grade ──► GRADERS[type]
   │                                          validate → equivalence → counterexample → partial grade
   ├─ live diagram (viz.js / Graphviz)               │
   └─ string tester + animation (local)              └─ signed in? INSERT submission ──► submissions
```

* The frontend parses and the backend validates and grades. The server never sees the
  text format; it receives JSON and validates it again.
* Two registries, one per side: `GRADERS` is in `backend/src/grading/__init__.py`, and
  `MODELS` is in `frontend/src/lib/models/index.ts`. If the keys don't match, the test
  `backend/tests/test_model_extensibility.py` will fail. There's no plugin architecture
  here: an explicit dictionary is easier to read and easier to test.
* Database migrations (`backend/alembic/versions/`) are run automatically upon starting the backend.
* API types for the frontend are generated from the backend's OpenAPI schema (`npm run
  gen:api` in `frontend/`).

## 4. Adding a model type (worked example: NFA)

Adding NFA support followed the steps below; the same steps apply to REs or CFGs.

1. JSON schema: add a JSON schema to `backend/src/schemas.py` (`NFASchema`).
2. Grader: create a `Grader` subclass in `backend/src/grading/<type>.py`
   (`NFAGrader`). If the model reduces to a DFA, subclass `DFAGrader` and override
   `to_dfa`. Otherwise implement `validate`, `check_equivalence`,
   `find_counterexample` and `partial_grade` (return `None` if it has no partial grading).
3. Register it in `GRADERS`.
4. Frontend model: add a `ModelDef` in `frontend/src/lib/models/<type>.ts`
   providing `parse`, `serialize` and `example`, plus `testString` and `toDiagram`
   if they make sense. Register it in `MODELS`. Set `teacherPicker: 'development'`
   until the type is ready for real use.
5. Optionally, a starter exercise: a new Alembic migration inserting rows from
   `src/seed_data.py` (see `002_nfa_starter_exercise.py`).
6. Tests for the grader in `backend/tests/` and for the parser in `frontend/tests/`.

`stub` is the smallest complete example of the entire path.

## 5. Decisions that were deliberate (don't "fix" without a reason)

* Guests are able to grade but no grades are saved for guests.
* Automatic loading of a saved attempt only fills an empty editor, so it never overwrites typing; the manual Restore last submission button replaces the current text (with Undo restore).
* Any teacher can review and mark any exercise. Only the owner of an exercise can edit it.
* Currently there is no way for students to view their teacher's marks (no UI for this).
* Teachers are promoted using a script (`python -m src.scripts.promote_teacher`), not the
  UI.
* The stub type is only visible in the teacher picker when `APP_ENV=development` is selected.
* `docker-compose.yml` contains a development stack (`npm run dev`, `uvicorn
  --reload`). It is not intended to be a hardened production deployment.
* Partial grading constants for scaling are taken from the publicly available backend of
  the Automata Tutor system before V3. These are provisional and are not calibrated
  against human grading.

## 6. Deploying for a real course

All of the following are needed for a production deployment. `RESEND_API_KEY` alone is insufficient.

1. `APP_ENV=production`
2. `SESSION_SECRET`: `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`
3. `RESEND_API_KEY` and an `EMAIL_FROM` on a DNS-verified domain (ask your university
   IT). Until this is done, Resend will only send emails to the account owner.
4. A Postgres database and `DATABASE_URL`
5. `PUBLIC_BACKEND_URL` — the API address accessed by students' browsers; and `BACKEND_URL`
   — the internal API address used by the frontend server.
6. `ALLOWED_EMAIL_DOMAINS`
7. CORS: `backend/src/main.py` only allows `http://localhost:5173`. Either add the
   origin of your frontend, or host your frontend and API behind a reverse proxy using
   the same hostname (which is easier if you want to use cookies).
8. Promote teacher accounts with the script.

Universities usually require student data to stay on approved systems, and
assessment submissions to go through the LMS (Canvas, Ed, Gradescope). Plan
hosting and ethics approval early, especially when the course is at a different
university from the developer.

## 7. Static practice site (pilot)

The COMP2022 pilot only needed practice and feedback, not accounts or marks. This
allowed the editor to be extracted into a backend-free static site that can be hosted
without university infrastructure ([live](https://tomatoau.pages.dev)):

* It's just plain HTML/JS deployed on Cloudflare Pages.
* The exercises are Markdown files that contain a hidden text-format solution so lecturers
  can add exercises without code.
* Equivalence and shortest counterexamples are implemented in-browser using breadth-first
  search over the pairs of (lazily) determinised subset construction states.

The static site shares the text format with this repo, but not the code. Features added
here after it split off (path animation, two-column layout, NFA grading on the server)
are not on the static site.

## 8. Known limitations and next steps

Rough priority order:

1. Calibrate partial grades against human markers, following Alur et al.'s evaluation:
   collect marked submissions, fit the scaling constants, and report agreement.
2. CFG exercises (see §4).
3. NFA edit distance: NFA partial grading currently uses only density and MOSEL.
4. Deploy the full system for one course (see §6) and run a properly recruited feedback
   survey. We ran a survey via the pilot but received no responses.
5. Student-facing marks and an export of marks (CSV) for the LMS.
6. SSO (Single Sign-On) instead of email codes, if supported by your university.
7. REs; a graphical editor as an alternative to text, if users ask for one. A small first
   step: let students drag states on the generated diagram and snap them to a grid,
   saving the positions with the submission. A text-only `Row =` syntax was prototyped
   and dropped as unintuitive.
8. A wider MOSEL fragment. The current one: ≤ 4 symbols, atoms and one ∧/∨. Profile it
   before widening.
9. Alphabet symbols with multiple characters. Both the parser and the string tester
   assume single-character alphabet symbols.

## 9. Running the checks

```bash
# backend (needs the automata_test database; see root README)
cd backend && uv run pytest && uv run ruff check .
# frontend
cd frontend && npm run check && npm run lint && npm test
```
