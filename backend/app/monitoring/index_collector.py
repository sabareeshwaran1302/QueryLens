from datetime import datetime, timezone
from typing import List, Optional

import psycopg

from app.core.logging import redact_sensitive_text
from app.schemas.common import FeatureAvailability
from app.schemas.index import (
    IndexAnalysisResponse,
    IndexRecommendationItem,
    IndexStatItem,
)


def collect_index_analysis(pg_conn: psycopg.Connection) -> IndexAnalysisResponse:
    now = datetime.now(timezone.utc)
    try:
        with pg_conn.cursor() as cur:
            cur.execute("SELECT stats_reset FROM pg_stat_database WHERE datname = current_database()")
            reset_row = cur.fetchone() or {}
            stats_reset_at: Optional[datetime] = reset_row.get("stats_reset")

            cur.execute(
                """
                SELECT
                    ui.schemaname AS schema_name,
                    ui.relname AS table_name,
                    ui.indexrelname AS index_name,
                    am.amname AS index_type,
                    pg_relation_size(ui.indexrelid)::bigint AS index_size_bytes,
                    COALESCE(ui.idx_scan, 0)::bigint AS idx_scan,
                    COALESCE(ui.idx_tup_read, 0)::bigint AS idx_tup_read,
                    COALESCE(ui.idx_tup_fetch, 0)::bigint AS idx_tup_fetch,
                    ix.indisunique AS is_unique,
                    ix.indisprimary AS is_primary,
                    COALESCE(ut.seq_scan, 0)::bigint AS table_seq_scan,
                    COALESCE(ut.idx_scan, 0)::bigint AS table_idx_scan,
                    COALESCE(ut.n_live_tup, 0)::bigint AS table_live_tuples
                FROM pg_stat_user_indexes ui
                JOIN pg_index ix ON ix.indexrelid = ui.indexrelid
                JOIN pg_class c ON c.oid = ui.indexrelid
                JOIN pg_am am ON am.oid = c.relam
                LEFT JOIN pg_stat_user_tables ut ON ut.relid = ui.relid
                ORDER BY pg_relation_size(ui.indexrelid) DESC, ui.idx_scan ASC
                """
            )
            index_rows = cur.fetchall()

            cur.execute(
                """
                SELECT
                    schemaname AS schema_name,
                    relname AS table_name,
                    COALESCE(seq_scan, 0)::bigint AS seq_scan,
                    COALESCE(idx_scan, 0)::bigint AS idx_scan,
                    COALESCE(seq_tup_read, 0)::bigint AS seq_tup_read,
                    COALESCE(n_live_tup, 0)::bigint AS n_live_tup,
                    pg_total_relation_size(relid)::bigint AS total_size_bytes
                FROM pg_stat_user_tables
                WHERE n_live_tup >= 1000
                  AND seq_scan > 100
                ORDER BY seq_tup_read DESC
                LIMIT 25
                """
            )
            seq_heavy_tables = cur.fetchall()
    except Exception as exc:
        return IndexAnalysisResponse(
            captured_at=now,
            indexes=[],
            recommendations=[],
            availability=FeatureAvailability(
                available=False,
                feature="pg_stat_user_indexes",
                reason=redact_sensitive_text(str(exc)),
                setup_hint="Ensure the monitoring user can read pg_stat_user_indexes and pg_stat_user_tables.",
            ),
        )

    indexes: List[IndexStatItem] = []
    recommendations: List[IndexRecommendationItem] = []

    for row in index_rows:
        idx_scan = int(row["idx_scan"])
        is_primary = bool(row["is_primary"])
        is_unique = bool(row["is_unique"])
        size_bytes = int(row["index_size_bytes"])

        note: Optional[str] = None
        if idx_scan == 0 and not is_primary and not is_unique:
            note = (
                "Zero observed index scans since last stats reset. Verify workload coverage "
                "and observation duration before considering removal."
            )
            if size_bytes >= 1024 * 1024:
                size_mb = round(size_bytes / (1024 * 1024), 2)
                recommendations.append(
                    IndexRecommendationItem(
                        schema_name=row["schema_name"],
                        table_name=row["table_name"],
                        category="low_scan_index",
                        severity="info",
                        title=f"Review zero-scan index '{row['index_name']}' ({size_mb} MB)",
                        rationale=(
                            f"Index '{row['index_name']}' on {row['schema_name']}.{row['table_name']} "
                            f"shows 0 scans since the current statistics window while occupying {size_mb} MB."
                        ),
                        suggested_sql=None,
                        caveat=(
                            "Do not drop an index solely because idx_scan is 0. Statistics may have been "
                            "reset recently, or the index may support periodic reporting/batch queries."
                        ),
                    )
                )

        indexes.append(
            IndexStatItem(
                schema_name=row["schema_name"],
                table_name=row["table_name"],
                index_name=row["index_name"],
                index_type=row["index_type"],
                index_size_bytes=size_bytes,
                idx_scan=idx_scan,
                idx_tup_read=int(row["idx_tup_read"]),
                idx_tup_fetch=int(row["idx_tup_fetch"]),
                is_unique=is_unique,
                is_primary=is_primary,
                table_seq_scan=int(row["table_seq_scan"]),
                table_idx_scan=int(row["table_idx_scan"]),
                table_live_tuples=int(row["table_live_tuples"]),
                observation_note=note,
            )
        )

    for tbl in seq_heavy_tables:
        seq_scan = int(tbl["seq_scan"])
        idx_scan = int(tbl["idx_scan"])
        live_tup = int(tbl["n_live_tup"])
        if seq_scan > max(100, idx_scan * 3):
            recommendations.append(
                IndexRecommendationItem(
                    schema_name=tbl["schema_name"],
                    table_name=tbl["table_name"],
                    category="high_sequential_scans",
                    severity="warning",
                    title=f"High sequential scan activity on '{tbl['table_name']}'",
                    rationale=(
                        f"Table {tbl['schema_name']}.{tbl['table_name']} (~{live_tup:,} live rows) "
                        f"recorded {seq_scan:,} sequential scans vs {idx_scan:,} index scans."
                    ),
                    suggested_sql=(
                        f"-- Inspect top WHERE/JOIN predicates on {tbl['schema_name']}.{tbl['table_name']} "
                        f"in Query Performance before adding an index:\n"
                        f"-- CREATE INDEX CONCURRENTLY idx_{tbl['table_name']}_<column> "
                        f"ON {tbl['schema_name']}.{tbl['table_name']}(<column>);"
                    ),
                    caveat=(
                        "PostgreSQL intentionally chooses sequential scans when queries read a large fraction "
                        "of a table or when the table fits in a few pages. Confirm selectivity with EXPLAIN."
                    ),
                )
            )

    return IndexAnalysisResponse(
        captured_at=now,
        indexes=indexes,
        recommendations=recommendations,
        stats_reset_at=stats_reset_at,
        availability=FeatureAvailability(available=True, feature="pg_stat_user_indexes"),
    )
