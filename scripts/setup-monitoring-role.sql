-- QueryLens Least-Privilege PostgreSQL Monitoring Role Setup
-- Run as a privileged administrator on the PostgreSQL database you want to monitor.

CREATE ROLE querylens_monitor WITH LOGIN PASSWORD 'replace-with-strong-password';

-- Grant built-in PostgreSQL monitoring privileges (PostgreSQL 10+)
GRANT pg_monitor TO querylens_monitor;
GRANT pg_read_all_stats TO querylens_monitor;

-- Allow connecting to the target database
GRANT CONNECT ON DATABASE your_database TO querylens_monitor;

-- Optional: To allow EXPLAIN on application tables in schema public without modifying data
GRANT USAGE ON SCHEMA public TO querylens_monitor;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO querylens_monitor;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO querylens_monitor;

-- Prevent any write privileges
REVOKE CREATE ON SCHEMA public FROM querylens_monitor;
