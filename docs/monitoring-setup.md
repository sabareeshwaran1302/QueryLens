# PostgreSQL Monitoring Setup Guide

QueryLens collects real observability metrics directly from PostgreSQL system catalogs and statistics views without installing agents on the target server.

## 1. Create a Dedicated Read-Only Monitoring Role

Use `scripts/setup-monitoring-role.sql` to create a non-superuser role:

```sql
CREATE ROLE querylens_monitor WITH LOGIN PASSWORD 'your-strong-password';
GRANT pg_monitor TO querylens_monitor;
GRANT pg_read_all_stats TO querylens_monitor;
GRANT CONNECT ON DATABASE your_database TO querylens_monitor;
GRANT USAGE ON SCHEMA public TO querylens_monitor;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO querylens_monitor;
```

> **Note**: Without `pg_read_all_stats`, PostgreSQL masks other users' active queries in `pg_stat_activity` as `<insufficient privilege>` and hides `pg_stat_statements` text. QueryLens surfaces this explicitly instead of substituting mock values.

## 2. Enable `pg_stat_statements`

`pg_stat_statements` requires preloading its shared library at PostgreSQL startup:

1. Edit `postgresql.conf`:
   ```ini
   shared_preload_libraries = 'pg_stat_statements'
   pg_stat_statements.track = all
   pg_stat_statements.max = 5000
   ```
2. Restart the PostgreSQL server.
3. Connect to the target database and create the extension:
   ```sql
   CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
   ```

## 3. Compatibility Across Versions

- **PostgreSQL 13+**: Reads `total_exec_time`, `mean_exec_time`, `min_exec_time`, `max_exec_time`, `stddev_exec_time`, and `pg_stat_statements_info.stats_reset`.
- **PostgreSQL 12**: Automatically falls back to `total_time`, `mean_time`, `min_time`, `max_time`, and `stddev_time` by inspecting `information_schema.columns`.
- **Missing Extension**: If `pg_stat_statements` is absent, dashboards and connection metrics continue working while Query Performance displays an actionable setup notice.
