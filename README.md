# Reconciliation

A tool for comparing transactions recorded by two systems (a ledger and a
statement), matching them up, and surfacing what doesn't agree.

## Demo

https://drive.google.com/file/d/1fLqFLAhONMkApYf_gqleJgeCEmQqNy3k/view?usp=sharing

## Tech stack

**Backend**

- Python
- FastAPI — HTTP API
- SQLModel — ORM / table definitions, on SQLite
- Pydantic Settings — configuration
- Pytest + httpx — testing (66 tests)

**Frontend**

- React 19 + TypeScript
- Vite — dev server / build
- TanStack Query — data fetching and caching
- React Router — routing
- Tailwind CSS — styling

## Architecture

```
backend/app/domain/       pure Python: canonical shape, adapters, matcher, comparator
backend/app/services/     ingestion, reconciliation, resolution
backend/app/api/          HTTP endpoints
backend/app/models.py     the tables
frontend/src/api/         one typed function per endpoint
frontend/src/pages/       dashboard, run results
```

- **Domain layer** — Every uploaded file is translated into one canonical
  transaction shape via a source-specific adapter (which column maps to which
  field, date formats, status vocabulary). Matching and comparison run on
  plain Python objects, with no database or web framework involved.
- **Services layer** — Ingestion (parsing + upserting transactions),
  reconciliation (running a match and recording the outcome), and resolution
  (recording a person's manual decision on an unmatched row).
- **API layer** — Thin FastAPI routes that call into the services layer.
- **Data model** — Source systems, uploaded files (deduped by content hash),
  current transaction state, full transaction version history, reconciliation
  runs, match records, field-level diffs, and manual resolutions. A run reads
  and writes nothing that a later run depends on except resolutions, so runs
  are repeatable.
- **Frontend** — A dashboard for uploading files and starting runs, and a run
  view for inspecting agreeing/differing/unmatched rows and resolving them by
  hand.

## Running it

Two terminals.

**Backend:**

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate   # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Serves the API at <http://127.0.0.1:8000> (interactive docs at `/docs`) and
creates `backend/reconciliation.db` on first start.

**Frontend:**

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The dev server proxies `/api` to port 8000, so
there is nothing else to configure.

**Tests:**

```bash
cd backend
.venv/Scripts/python -m pytest
```

Sample data for a manual walkthrough is in `backend/sample_data/`.
