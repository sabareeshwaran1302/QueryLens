# Development Guide

## Local Backend Setup (Without Docker)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env
# Ensure DATABASE_URL and ENCRYPTION_KEYS are set in backend/.env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Celery Worker & Beat

```bash
cd backend
celery -A app.workers.celery_app:celery_app worker -B --loglevel=info
```

Without Redis running, the API still works and snapshots are created when the dashboard is refreshed. The Celery worker is required for scheduled polling and alert evaluation.

## Local Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

## Running Tests & Linters

Backend:
```bash
cd backend
ruff check app
pytest app/tests -v
```

Frontend:
```bash
cd frontend
npm run build
npm test
```

## PostgreSQL Integration Testing

To execute integration tests against a real PostgreSQL instance:

```bash
TEST_PG_DSN="postgresql://postgres:password@localhost:5432/querylens_test" pytest app/tests/test_pg_integration.py -v
```
