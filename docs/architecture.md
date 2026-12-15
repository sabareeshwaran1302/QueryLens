# QueryLens Architecture

QueryLens separates its internal application state from external monitored PostgreSQL instances so observability workloads never mix with user metadata or credentials.

## System Topology

```mermaid
flowchart TB
    Dev["Developer Browser (React + TypeScript)"] -->|"HTTPS / REST JSON"| API["FastAPI Backend (/api/v1)"]
    API -->|"SQLAlchemy 2.x + Psycopg 3"| AppDB[("Application PostgreSQL")]
    API -->|"Enqueue / Schedule"| Redis[("Redis Broker")]
    Redis --> Celery["Celery Monitoring Workers"]
    Celery -->|"Read-only + Timeout"| MonDB[("Monitored PostgreSQL Databases")]
    API -->|"On-demand EXPLAIN / Live Stats"| MonDB
    Celery -->|"Persist Snapshots & Alerts"| AppDB
```

## Core Subsystems

1. **Authentication & Workspace Isolation (`app/api/v1/auth.py`, `workspaces.py`)**
   - Passwords hashed with Argon2id.
   - Stateless JWT access tokens (`Authorization: Bearer`) and explicit role checks (`owner`, `admin`, `member`, `viewer`) enforced per workspace.
   - Every connection, snapshot, analysis, alert, and report belongs to a workspace and verifies membership on each request.

2. **Connection & Credential Security (`app/core/encryption.py`, `app/monitoring/pg_client.py`)**
   - Monitored database passwords are encrypted at rest using `MultiFernet` (supporting key rotation via comma-separated `ENCRYPTION_KEYS`).
   - API responses mask credentials completely (`has_password` boolean only).
   - Host resolution checks protect against SSRF (blocking link-local metadata endpoints and, when configured, private RFC1918/loopback ranges).
   - Connections enforce `connect_timeout`, `statement_timeout`, SSL mode configuration, and `default_transaction_read_only = on`.

3. **PostgreSQL Monitoring Engine (`app/monitoring/`)**
   - `metrics.py`: Queries `pg_database_size()`, `pg_stat_database`, and `pg_stat_activity` for live metrics, connection states, cache hit ratio, TPS, deadlocks, and long-running queries.
   - `query_collector.py`: Checks `pg_stat_statements` installation/permissions and queries normalized execution statistics (calls, mean/min/max/stddev/total time, rows, shared buffer hits/reads), handling PostgreSQL 12 vs 13+ column differences (`total_time` vs `total_exec_time`).
   - `index_collector.py`: Queries `pg_stat_user_indexes`, `pg_stat_user_tables`, and `pg_indexes` to gather scan counts, sizes, tuple reads/fetches, and sequential scan pressure.
   - `plan_analyzer.py`: Uses `sqlglot` AST parsing to reject multi-statement payloads, DDL/DML/utility statements, and side-effecting functions before running `EXPLAIN (FORMAT JSON)` inside a rolled-back read-only transaction. Optional `EXPLAIN ANALYZE` requires explicit confirmation, strict statement timeout, and `SELECT`/`WITH` validation.

4. **Historical Analytics, Alerts & Workers (`app/workers/`)**
   - Celery Beat triggers periodic collection across active connections.
   - Snapshots (`monitoring_snapshots`, `query_statistics`) feed historical trend charts and regression detection.
   - Alert rules evaluate connection utilization, cache hit ratio, database size, slow query thresholds, and long-running queries, creating deduped `alert_events`.

5. **Reporting (`app/services/report_service.py`)**
   - Generates downloadable CSV summaries and structured PDF reports via ReportLab containing database metadata, metric snapshots, slow queries, and active alerts.
