# Security Architecture

QueryLens connects to external PostgreSQL instances and handles sensitive operational metadata. The controls below are enforced across the stack.

## 1. Authentication & Authorization
- **Password Hashing**: Argon2id (`time_cost=3`, `memory_cost=65536`, `parallelism=4`) via `argon2-cffi`. Automatic rehash check on login.
- **Session Tokens**: Short-lived JWT access tokens (`30 min` default) and refresh tokens (`7 days`).
- **Workspace Isolation & RBAC**: Every connection, dashboard, query statistic, alert, and report resolves membership through `workspace_members`. Users outside a workspace receive `403 Forbidden`. Role gates (`viewer`, `member`, `admin`, `owner`) control read vs mutation actions.

## 2. Credential Protection
- **Encryption at Rest**: Monitored PostgreSQL passwords are encrypted with `cryptography.fernet.MultiFernet` using `ENCRYPTION_KEYS`.
- **Key Rotation**: Configure `ENCRYPTION_KEYS="new_key,old_key"` to decrypt tokens created under `old_key` while encrypting new/rotated values under `new_key`.
- **Zero Credential Leakage**: API schemas expose only `has_password: bool`. Logging filters (`SensitiveDataFilter`) redact DSN credentials and JSON secret fields before emitting structured logs.

## 3. Monitored Database Safety
- **Read-Only Sessions**: Monitoring connections issue `SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY` and enforce `statement_timeout` + `connect_timeout`.
- **SQL Analyzer AST Guard**: `app/monitoring/plan_analyzer.py` parses input with `sqlglot` (PostgreSQL dialect) rather than relying solely on regexes:
  - Rejects multiple statements (`SELECT 1; DROP TABLE ...`).
  - Rejects non-query statements (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`, `COPY`, `GRANT`, `VACUUM`, etc.), including mutating CTEs.
  - Blocks side-effecting functions (`pg_sleep`, `pg_terminate_backend`, `pg_cancel_backend`, `dblink`, `lo_import`, `lo_export`, `nextval`, `setval`).
- **Safe EXPLAIN Defaults**: Runs `EXPLAIN (FORMAT JSON)` without executing the statement. `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` is opt-in, requires explicit `confirm_execution=true`, and runs inside `BEGIN READ ONLY` followed unconditionally by `ROLLBACK`.

## 4. Network / SSRF & Transport Controls
- **SSRF Validation**: `validate_target_host()` resolves hostnames before connecting and rejects cloud metadata (`169.254.169.254/32`), link-local, multicast, and CGNAT ranges. Set `SSRF_ALLOW_PRIVATE_NETWORKS=false` in production to block private RFC1918 and loopback addresses.
- **SSL Modes**: Per-connection `sslmode` (`prefer`, `require`, `verify-ca`, `verify-full`, etc.) is forwarded directly to `psycopg`.
- **Rate Limiting**: Auth endpoints (`/auth/login`, `/auth/register`, `/auth/refresh`) and API routes enforce sliding-window rate limits backed by Redis (with in-memory fallback).

## 5. Production Checklist
- Set `ENVIRONMENT=production` so startup rejects placeholder secrets.
- Replace `JWT_SECRET_KEY` and `ENCRYPTION_KEYS` with generated values and keep them out of version control.
- Set `SSRF_ALLOW_PRIVATE_NETWORKS=false` unless QueryLens must reach private networks.
- Restrict `CORS_ORIGINS` to trusted frontend origins.
- Enable authentication on PostgreSQL and Redis and use TLS (`sslmode=require` or stricter) for monitored connections.
- Review `audit_logs` for workspace and connection changes.
