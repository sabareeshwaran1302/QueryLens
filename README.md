# QueryLens

**See Your Queries. Understand Your Database. Optimize Performance.**

QueryLens is a full-stack PostgreSQL performance monitoring, query analysis, and optimization platform. It enables engineering teams to connect external PostgreSQL instances, collect live server and query metrics, inspect execution plans safely, track historical trends, configure threshold alerts, and export diagnostic reports.

---

## Problem Statement

As PostgreSQL-backed applications scale, performance regressions often surface gradually: unindexed foreign keys cause repeated sequential scans, connection pools saturate, cache hit ratios drop, and high-frequency queries consume disproportionate CPU time. Investigating these symptoms manually across `psql`, server logs, and ad-hoc `EXPLAIN` runs slows down incident response. QueryLens centralizes database observability and safe query plan inspection in a single workspace-scoped platform.

## Key Features

- **Multi-Workspace RBAC & Authentication**: Argon2id password hashing, JWT access/refresh authentication, workspace isolation, and role-based permissions (`owner`, `admin`, `member`, `viewer`).
- **Encrypted Connection Management**: External PostgreSQL credentials encrypted at rest using Fernet (`MultiFernet` key rotation support), configurable SSL modes, SSRF host validation, and live connectivity diagnostics.
- **Live PostgreSQL Monitoring**: Real metrics queried directly from `pg_database_size()`, `pg_stat_database`, `pg_stat_activity`, and `pg_stat_user_tables` (size, active/idle/waiting connections, cache hit ratio, TPS, deadlocks, tuple activity, and health score).
- **Query Performance Analytics**: Integrates with `pg_stat_statements` (PostgreSQL 12 and 13+) for aggregated call counts, mean/min/max/stddev/total execution time, buffer hits/reads, sorting, filtering, pagination, and regression detection.
- **Safe SQL Analyzer & Interactive Plan Tree**: Parses SQL with `sqlglot` AST validation to block mutating statements, stacked queries, and side-effecting functions before running `EXPLAIN (FORMAT JSON)`. Visualizes the operator tree with click-to-inspect cost, row estimates, buffer metrics, findings, and index recommendations. Opt-in `EXPLAIN ANALYZE` requires explicit confirmation and runs inside a rolled-back `READ ONLY` transaction with strict statement timeouts.
- **Query Comparison**: Side-by-side execution plan and planner cost comparison between two SQL variants.
- **Index Analysis**: Inspects `pg_stat_user_indexes` and table sequential scan pressure, surfacing evidence-based investigation notes without naively flagging zero-scan indexes as unused.
- **Historical Snapshots & Alerting**: Celery + Redis background workers capture periodic snapshots, detect query latency regressions, evaluate threshold alerts, and avoid alert storms with deduplication.
- **CSV & PDF Reporting**: Generates downloadable performance summary reports via ReportLab and CSV exports.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Monaco Editor, TanStack Query, React Hook Form, Zod |
| Backend | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.x, Psycopg 3, Alembic, SQLGlot, ReportLab |
| Security | Argon2id (`argon2-cffi`), JWT (`PyJWT`), `MultiFernet` (`cryptography`), SSRF IP/CIDR validation, rate limiting |
| Background Processing | Celery 5, Redis 7 |
| Databases | PostgreSQL (application metadata + external monitored PostgreSQL targets) |
| Testing & CI | Pytest, Vitest, React Testing Library, Ruff, GitHub Actions |
| Deployment | Docker, Docker Compose, Nginx |

---

## Architecture

QueryLens strictly separates its **Application Database** (users, workspaces, encrypted connections, snapshots, alerts, reports) from **Monitored PostgreSQL Databases**.

```mermaid
flowchart LR
    UI["React + TypeScript UI"] -->|"REST /api/v1"| API["FastAPI Backend"]
    API -->|"SQLAlchemy 2.x"| AppDB[("Application PostgreSQL")]
    API -->|"Live Metrics & EXPLAIN"| MonDB[("Monitored PostgreSQL")]
    Redis[("Redis Broker")] --> Worker["Celery Worker & Beat"]
    Worker -->|"Read-only Polling"| MonDB
    Worker -->|"Snapshots & Alert Events"| AppDB
```

See [docs/architecture.md](docs/architecture.md) and [docs/database-schema.md](docs/database-schema.md) for detailed diagrams and schema documentation.

---

## Quick Start with Docker Compose

1. **Create your environment file:**

   ```bash
   cp .env.example .env
   ```

   Generate valid secrets for `JWT_SECRET_KEY` and `ENCRYPTION_KEYS`:

   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

2. **Start the full stack** (Frontend, FastAPI Backend, Celery Worker, Application DB, Redis, and a pre-seeded Sample Monitored DB with `pg_stat_statements` enabled):

   ```bash
   docker compose up --build -d
   ```

3. **Access the services:**
   - Web UI: `http://localhost:3000`
   - API Docs (Swagger UI): `http://localhost:8000/docs`
   - Sample Monitored PostgreSQL (inside Docker network): host `sample-monitored-db`, port `5432`, database `ecommerce`, user `querylens_monitor`, password `querylens_monitor_dev`

---

## Local Development Setup

Refer to [docs/development-guide.md](docs/development-guide.md) for running backend, Celery workers, and Vite frontend locally without Docker.

### Environment Variables

Copy `.env.example` to `.env` before starting the stack. The main variables are:

| Variable | Description |
|---|---|
| `DATABASE_URL` | Application PostgreSQL connection URL |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis URLs for the Celery worker |
| `JWT_SECRET_KEY` | Signing key for access and refresh tokens |
| `ENCRYPTION_KEYS` | Fernet key(s) used to encrypt monitored database passwords |
| `CORS_ORIGINS` | Comma-separated frontend origins allowed to call the API |
| `SSRF_ALLOW_PRIVATE_NETWORKS` | Set to `false` in production to block private target hosts |
| `VITE_API_BASE_URL` | API base URL used by the frontend build |

## PostgreSQL Monitoring & `pg_stat_statements` Setup

Refer to [docs/monitoring-setup.md](docs/monitoring-setup.md) and [`scripts/setup-monitoring-role.sql`](scripts/setup-monitoring-role.sql) for least-privilege monitoring role setup and `pg_stat_statements` configuration.

## Security Considerations

Refer to [docs/security.md](docs/security.md) for details on Argon2id hashing, Fernet key rotation, SSRF protections, read-only session enforcement, and AST-based SQL analyzer controls.

## Testing

```bash
# Backend lint & tests
cd backend
ruff check app
pytest app/tests -v

# Frontend typecheck, build & tests
cd frontend
npm run build
npm test
```

## Known Limitations

- `pg_stat_statements` provides aggregated statistics since the last statistics reset rather than per-execution traces.
- Query text visibility in `pg_stat_activity` for other database roles requires granting `pg_read_all_stats` to the monitoring user.
- In-app alert events are active out of the box; outbound email/webhook notification channels are designed as future extensions.

## Future Improvements

- Outbound Slack, PagerDuty, and SMTP alert dispatchers.
- Table bloat and autovacuum lag telemetry panels.
- Read-replica replication lag monitoring.
