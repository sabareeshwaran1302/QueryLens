# Troubleshooting

## Query Performance shows a setup notice
`pg_stat_statements` is not enabled or is not preloaded. Follow [monitoring-setup.md](monitoring-setup.md) and restart PostgreSQL after changing `postgresql.conf`.

## Query text is hidden as `<insufficient privilege>`
The monitoring role needs `pg_read_all_stats`. Run the grants in [monitoring-setup.md](monitoring-setup.md) and reconnect.

## Backend starts with missing environment settings
The backend reads `.env` from the `backend/` directory when started there. Copy `.env.example` to `backend/.env` and set `DATABASE_URL`, `JWT_SECRET_KEY`, and `ENCRYPTION_KEYS`.

## Connection test fails with a timeout
Check that the host and port are reachable from the backend container or host, that the database accepts connections from that address (`pg_hba.conf`), and that `sslmode` matches the server configuration.

## Dashboard works but snapshots never update
Celery needs Redis. Start Redis and the worker with `celery -A app.workers.celery_app:celery_app worker -B --loglevel=info`. Refreshing the dashboard still creates a snapshot on demand.

## Port already in use
The API uses port `8000` and Vite uses `5173`. Stop the process using the port or start with another port, for example `uvicorn app.main:app --reload --port 8001`.

## Alembic migrations fail to connect
Make sure `DATABASE_URL` uses the `postgresql+psycopg://` driver prefix and that the application database exists before running `alembic upgrade head`.
