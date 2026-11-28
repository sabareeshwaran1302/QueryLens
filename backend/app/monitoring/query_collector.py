from datetime import datetime
from typing import List, Optional, Tuple

import psycopg

from app.core.logging import redact_sensitive_text
from app.schemas.common import FeatureAvailability
from app.schemas.query import QueryStatItem

SORT_COLUMN_MAP = {
    "total_exec_time_ms": "total_exec_time_ms",
    "mean_exec_time_ms": "mean_exec_time_ms",
    "max_exec_time_ms": "max_exec_time_ms",
    "calls": "calls",
    "rows": "rows",
    "shared_blks_read": "shared_blks_read",
}


def check_pg_stat_statements(pg_conn: psycopg.Connection) -> Tuple[FeatureAvailability, bool]:
    """Verify pg_stat_statements extension availability and detect column naming (PG 12 vs 13+)."""
    try:
        with pg_conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_extension WHERE extname = 'pg_stat_statements'")
            ext_exists = cur.fetchone() is not None
            if not ext_exists:
                return (
                    FeatureAvailability(
                        available=False,
                        feature="pg_stat_statements",
                        reason="The pg_stat_statements extension is not created in this database.",
                        setup_hint=(
                            "Add 'pg_stat_statements' to shared_preload_libraries in postgresql.conf, "
                            "restart PostgreSQL, and run: CREATE EXTENSION IF NOT EXISTS pg_stat_statements;"
                        ),
                    ),
                    True,
                )

            cur.execute("SELECT 1 FROM pg_stat_statements LIMIT 1")
            cur.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_name = 'pg_stat_statements'
                """
            )
            cols = {row["column_name"] for row in cur.fetchall()}
            uses_exec_time_cols = "total_exec_time" in cols
            return (
                FeatureAvailability(available=True, feature="pg_stat_statements"),
                uses_exec_time_cols,
            )
    except Exception as exc:
        pg_conn.rollback()
        msg = redact_sensitive_text(str(exc))
        hint = (
            "Ensure 'pg_stat_statements' is listed in shared_preload_libraries and grant "
            "pg_read_all_stats (or SELECT on pg_stat_statements) to the monitoring user."
        )
        return (
            FeatureAvailability(
                available=False,
                feature="pg_stat_statements",
                reason=msg,
                setup_hint=hint,
            ),
            True,
        )


def collect_query_statistics(
    pg_conn: psycopg.Connection,
    page: int = 1,
    page_size: int = 25,
    sort_by: str = "total_exec_time_ms",
    sort_dir: str = "desc",
    search: Optional[str] = None,
) -> Tuple[List[QueryStatItem], int, FeatureAvailability]:
    availability, uses_exec_time = check_pg_stat_statements(pg_conn)
    if not availability.available:
        return [], 0, availability

    total_col = "s.total_exec_time" if uses_exec_time else "s.total_time"
    mean_col = "s.mean_exec_time" if uses_exec_time else "s.mean_time"
    min_col = "s.min_exec_time" if uses_exec_time else "s.min_time"
    max_col = "s.max_exec_time" if uses_exec_time else "s.max_time"
    stddev_col = "s.stddev_exec_time" if uses_exec_time else "s.stddev_time"

    order_expr = SORT_COLUMN_MAP.get(sort_by, "total_exec_time_ms")
    direction = "ASC" if sort_dir.lower() == "asc" else "DESC"

    stats_reset_at: Optional[datetime] = None
    with pg_conn.cursor() as cur:
        try:
            cur.execute("SELECT stats_reset FROM pg_stat_statements_info")
            info_row = cur.fetchone()
            if info_row:
                stats_reset_at = info_row.get("stats_reset")
        except Exception:
            pg_conn.rollback()

        where_clauses = [
            "s.dbid = (SELECT oid FROM pg_database WHERE datname = current_database())",
            "s.query IS NOT NULL",
        ]
        params: dict = {"limit": page_size, "offset": (page - 1) * page_size}
        if search:
            where_clauses.append("s.query ILIKE %(search)s")
            params["search"] = f"%{search.strip()}%"

        where_sql = " AND ".join(where_clauses)

        cur.execute(
            f"SELECT COUNT(*)::int AS total FROM pg_stat_statements s WHERE {where_sql}",
            params,
        )
        total = int((cur.fetchone() or {}).get("total") or 0)

        cur.execute(
            f"""
            SELECT
                s.queryid::text AS query_id,
                s.query AS query_text,
                s.calls::bigint AS calls,
                ROUND({total_col}::numeric, 3)::float AS total_exec_time_ms,
                ROUND({mean_col}::numeric, 3)::float AS mean_exec_time_ms,
                ROUND({min_col}::numeric, 3)::float AS min_exec_time_ms,
                ROUND({max_col}::numeric, 3)::float AS max_exec_time_ms,
                ROUND({stddev_col}::numeric, 3)::float AS stddev_exec_time_ms,
                s.rows::bigint AS rows,
                s.shared_blks_hit::bigint AS shared_blks_hit,
                s.shared_blks_read::bigint AS shared_blks_read,
                s.temp_blks_written::bigint AS temp_blks_written
            FROM pg_stat_statements s
            WHERE {where_sql}
            ORDER BY {order_expr} {direction} NULLS LAST
            LIMIT %(limit)s OFFSET %(offset)s
            """,
            params,
        )
        rows = cur.fetchall()

    items: List[QueryStatItem] = []
    for row in rows:
        hit = int(row.get("shared_blks_hit") or 0)
        read = int(row.get("shared_blks_read") or 0)
        total_blk = hit + read
        cache_hit_pct = round((hit / total_blk) * 100.0, 2) if total_blk > 0 else None
        items.append(
            QueryStatItem(
                query_id=str(row.get("query_id") or "0"),
                query_text=row.get("query_text") or "",
                calls=int(row.get("calls") or 0),
                total_exec_time_ms=float(row.get("total_exec_time_ms") or 0.0),
                mean_exec_time_ms=float(row.get("mean_exec_time_ms") or 0.0),
                min_exec_time_ms=float(row.get("min_exec_time_ms") or 0.0),
                max_exec_time_ms=float(row.get("max_exec_time_ms") or 0.0),
                stddev_exec_time_ms=float(row.get("stddev_exec_time_ms") or 0.0),
                rows=int(row.get("rows") or 0),
                shared_blks_hit=hit,
                shared_blks_read=read,
                temp_blks_written=int(row.get("temp_blks_written") or 0),
                cache_hit_pct=cache_hit_pct,
                stats_reset_at=stats_reset_at,
            )
        )

    return items, total, availability
