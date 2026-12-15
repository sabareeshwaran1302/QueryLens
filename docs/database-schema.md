# Application Database Schema

QueryLens stores all application state inside a dedicated PostgreSQL database, completely isolated from monitored PostgreSQL instances.

## Entity Relationship Overview

```mermaid
erDiagram
    users ||--o{ workspace_members : belongs_to
    workspaces ||--o{ workspace_members : has
    workspaces ||--o{ database_connections : owns
    workspaces ||--o{ alerts : configures
    database_connections ||--o{ monitoring_snapshots : captures
    database_connections ||--o{ query_statistics : records
    database_connections ||--o{ query_analysis : stores
    database_connections ||--o{ index_analysis : snapshots
    database_connections ||--o{ alert_events : triggers
    alerts ||--o{ alert_events : emits
    database_connections ||--o{ reports : generates
```

## Tables

| Table | Purpose | Key Constraints |
|---|---|---|
| `users` | Registered developer accounts | UUID PK, unique `email`, Argon2id `password_hash` |
| `workspaces` | Logical team/project boundaries | UUID PK, unique `slug`, FK `owner_id` -> `users.id` |
| `workspace_members` | Role-based membership (`owner`, `admin`, `member`, `viewer`) | Unique `(workspace_id, user_id)` |
| `database_connections` | External PostgreSQL targets & Fernet-encrypted credentials | Unique `(workspace_id, name)`, never stores plaintext password |
| `monitoring_snapshots` | Time-series database health & activity snapshots | Indexed on `(connection_id, captured_at)` |
| `query_statistics` | Historical snapshots from `pg_stat_statements` | Indexed on `connection_id`, `query_id`, `captured_at` |
| `query_analysis` | Saved `EXPLAIN` JSON plans, findings, and recommendations | FK `connection_id`, `user_id` |
| `index_analysis` | Periodic index scan & table sequential scan records | Indexed on `(connection_id, captured_at)` |
| `alerts` | Threshold alert definitions per connection or workspace | FK `workspace_id`, nullable `connection_id` |
| `alert_events` | Triggered alert incidents with deduplication & resolution tracking | Indexed on `status`, `triggered_at` |
| `reports` | Generated CSV/PDF export metadata and summary payload | FK `workspace_id`, `connection_id` |
| `audit_logs` | Security and resource mutation audit trail | Indexed on `workspace_id`, `user_id`, `action` |

## Migrations

Schema changes are managed by Alembic in `backend/alembic/`. Run migrations with:

```bash
alembic upgrade head
```
