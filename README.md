# Tomatoau

This is a self-hostable web application for teaching models of computation. It was
developed for an undergraduate thesis at UNSW. It allows students to enter DFAs and NFAs
in a simple text language, visualises them as they are being typed, lets them step
through test words on the diagram, and immediately gives feedback about whether it is
exactly equivalent to the solution DFA/NFA (and if not, provides the shortest
counterexample) and computes a partial grade based on Alur et al. (2013). Teachers are
able to create exercises and review the most recent submission from each student to
assign marks.

| Path | What it is |
| ---- | ---------- |
| [`backend/`](backend/README.md) | FastAPI service: database, auth, grading engine |
| [`frontend/`](frontend/README.md) | SvelteKit frontend for students and teachers |
| [`docs/GUIDE.md`](docs/GUIDE.md) | Architecture, extending with new models, and deployment notes |

There is also a separate static practice website without a backend
([live](https://tomatoau.pages.dev)) built from the same editor for the COMP2022 pilot.
See [docs/GUIDE.md](docs/GUIDE.md) for the relationship.

---

## Getting Started (local, no Docker)

### Prerequisites
- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Node.js 20+ and npm
- PostgreSQL 16+ listening on `localhost:5432`

### 1. Environment

```bash
cp .env.example .env
```

The defaults in `.env.example` work for local development.

### 2. PostgreSQL

Install Postgres 16+ natively, then create the role and databases once:

```bash
sudo pacman -S postgresql   # or your distro's package
# start the service following distro docs, then:
sudo -u postgres psql -c "CREATE USER automata WITH PASSWORD 'change_me_local_password' CREATEDB;"
sudo -u postgres psql -c "CREATE DATABASE automata OWNER automata;"
sudo -u postgres psql -c "CREATE DATABASE automata_test OWNER automata;"
```

If you have trouble installing Postgres locally, you can run the database container instead:

```bash
docker compose up db -d
docker compose exec db psql -U automata -d postgres -c "CREATE DATABASE automata_test OWNER automata;"
```

`automata_test` is used by tests.

### 3. Backend

```bash
cd backend
uv sync --group dev
uv run uvicorn src.main:app --reload --port 8000
```

The repo-root `.env` is loaded on startup. Then `alembic upgrade head` is executed. This creates tables and inserts the starter exercises (three DFAs and one NFA on a fresh database).

- API: http://localhost:8000
- Docs: http://localhost:8000/docs

### 4. Frontend

```bash
cd frontend
npm install
npm run dev
```

Vite reads the `PUBLIC_BACKEND_URL` environment variable from the repo-root `.env`.

- App: http://localhost:5173

### Sign in

Sign-in works by entering your email address and then entering the code that is sent to
you via email. After you sign in, your browser will remember you by storing a session
cookie. During development the sign-in code is displayed on the sign-in page. To enable
email code delivery for deployments `RESEND_API_KEY` is required.

### Promote a teacher

Sign in once as that user, then:

```bash
cd backend
uv run python -m src.scripts.promote_teacher their@email.edu
```

---

## Docker Compose Install

```bash
cp .env.example .env
docker compose up --build
```
