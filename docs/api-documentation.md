# API Documentation

All endpoints are versioned under `/api/v1` and documented interactively via OpenAPI/Swagger at `/docs` and ReDoc at `/redoc`.

## Authentication
- `POST /api/v1/auth/register` — Create user, default workspace, and return JWT tokens.
- `POST /api/v1/auth/login` — Verify Argon2id password and return tokens.
- `POST /api/v1/auth/refresh` — Rotate access/refresh JWT pair.
- `POST /api/v1/auth/logout` — Record logout audit event.
- `GET /api/v1/auth/me` & `PATCH /api/v1/auth/me` — Inspect or update current user profile.

## Workspaces
- `GET /api/v1/workspaces` — List workspaces for the authenticated user.
- `POST /api/v1/workspaces` — Create a new workspace.
- `GET /api/v1/workspaces/{id}` — Get workspace details and member list.
- `PATCH /api/v1/workspaces/{id}` & `DELETE /api/v1/workspaces/{id}` — Update or delete workspace.
- `POST /api/v1/workspaces/{id}/members` & `PATCH /api/v1/workspaces/{id}/members/{member_id}` — Invite members and manage roles.

## Database Connections
Pass `X-Workspace-Id` header to scope requests to a specific workspace (defaults to the user's primary workspace).
- `GET /api/v1/connections` — List workspace connections (passwords excluded).
- `POST /api/v1/connections` — Encrypt credentials and store connection.
- `GET /api/v1/connections/{id}`, `PATCH /api/v1/connections/{id}`, `DELETE /api/v1/connections/{id}`
- `POST /api/v1/connections/{id}/test` — Test live connectivity, SSL, latency, and `pg_stat_statements` status.

## Monitoring, Queries & Activity
- `GET /api/v1/connections/{id}/dashboard` — Live metrics, recent snapshot history, top slow/expensive queries, and recent alerts.
- `GET /api/v1/connections/{id}/metrics` — Live `pg_stat_database`, `pg_database_size`, and health score breakdown.
- `GET /api/v1/connections/{id}/queries` — Paginated, sortable, searchable `pg_stat_statements` rows.
- `GET /api/v1/connections/{id}/queries/top-slow` & `top-expensive`
- `GET /api/v1/connections/{id}/queries/{query_id}` — Query breakdown + historical regression detection.
- `GET /api/v1/connections/{id}/activity` — Live `pg_stat_activity` sessions and long-running query count.
- `GET /api/v1/connections/{id}/indexes` & `indexes/recommendations` — Index usage stats and evidence-based notes.

## SQL Analyzer & Plan Comparison
- `POST /api/v1/connections/{id}/analyze` — Validate read-only SQL via AST and run `EXPLAIN (FORMAT JSON)`.
- `POST /api/v1/connections/{id}/explain` — Alias for `/analyze`.
- `POST /api/v1/connections/{id}/compare-plans` — Compare two read-only SQL variants side by side.
- `GET /api/v1/connections/{id}/analysis` & `analysis/{analysis_id}` — Saved analysis history.

## Historical Analytics, Alerts & Reports
- `GET /api/v1/connections/{id}/analytics/history?period_hours=24`
- `GET /api/v1/connections/{id}/analytics/summary?period_hours=24`
- `GET /api/v1/alerts`, `POST /api/v1/alerts`, `PATCH /api/v1/alerts/{id}`, `DELETE /api/v1/alerts/{id}`
- `GET /api/v1/alerts/events`, `POST /api/v1/alerts/events/{id}/resolve`
- `GET /api/v1/reports`, `POST /api/v1/reports`, `GET /api/v1/reports/{id}/download`
- `GET /api/v1/audit-logs` — Workspace security audit trail.

## Health Check
- `GET /health` — Liveness check that returns the API status. This route is not versioned and does not require authentication.

## Authentication Header
Send the access token on protected routes:

```bash
curl -H "Authorization: Bearer <access_token>"   http://localhost:8000/api/v1/workspaces
```
