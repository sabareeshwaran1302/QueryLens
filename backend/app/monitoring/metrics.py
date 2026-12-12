from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import psycopg

from app.core.logging import redact_sensitive_text
from app.models.monitoring_snapshot import MonitoringSnapshot
from app.schemas.common import FeatureAvailability
from app.schemas.monitoring import (
    ActiveSessionItem,
    ConnectionActivityResponse,
    HealthBreakdown,
    MetricsSummary,
)


def compute_health_score(
    connection_utilization_pct: float,
    cache_hit_ratio: float,
    deadlocks: int,
    seq_scans: int,
    idx_scans: int,
) -> HealthBreakdown:
    score = 100
    factors: List[str] = []

    if connection_utilization_pct >= 90:
        score -= 25
        factors.append(f"Critical connection utilization ({connection_utilization_pct:.1f}%)")
    elif connection_utilization_pct >= 75:
        score -= 12
        factors.append(f"Elevated connection utilization ({connection_utilization_pct:.1f}%)")

    if cache_hit_ratio < 90.0:
        score -= 25
        factors.append(f"Low cache hit ratio ({cache_hit_ratio:.2f}%)")
    elif cache_hit_ratio < 95.0:
        score -= 10
        factors.append(f"Moderate cache hit ratio ({cache_hit_ratio:.2f}%)")

    if deadlocks > 0:
        penalty = min(20, deadlocks * 5)
        score -= penalty
        factors.append(f"Detected {deadlocks} deadlock(s) since stats reset")

    total_scans = seq_scans + idx_scans
    if total_scans > 1000:
        seq_share = (seq_scans / total_scans) * 100.0
        if seq_share > 70.0:
            score -= 10
            factors.append(f"High sequential scan share ({seq_share:.1f}% of table scans)")

    score = max(0, min(100, score))
    if score >= 85:
        status = "healthy"
    elif score >= 65:
        status = "degraded"
    else:
        status = "critical"

    if not factors:
        factors.append("All monitored database indicators are within healthy operating ranges")

    return HealthBreakdown(score=score, status=status, factors=factors)


def collect_database_metrics(
    pg_conn: psycopg.Connection,
    prev_snapshot: Optional[MonitoringSnapshot] = None,
) -> Tuple[MetricsSummary, Dict[str, Any]]:
    now = datetime.now(timezone.utc)
    with pg_conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                pg_database_size(current_database()) AS db_size_bytes,
                current_setting('max_connections')::int AS max_connections,
                version() AS pg_version,
                current_setting('server_version') AS server_version,
                pg_postmaster_start_time() AS postmaster_start_time
            """
        )
        base_info = cur.fetchone() or {}

        cur.execute(
            """
            SELECT
                numbackends,
                xact_commit,
                xact_rollback,
                blks_read,
                blks_hit,
                tup_returned,
                tup_fetched,
                tup_inserted,
                tup_updated,
                tup_deleted,
                deadlocks,
                stats_reset
            FROM pg_stat_database
            WHERE datname = current_database()
            """
        )
        stat_db = cur.fetchone() or {}

        cur.execute(
            """
            SELECT
                count(*)::int AS total_connections,
                count(*) FILTER (WHERE state = 'active')::int AS active_connections,
                count(*) FILTER (WHERE state = 'idle')::int AS idle_connections,
                count(*) FILTER (WHERE wait_event_type IS NOT NULL AND state = 'active')::int
                    AS waiting_connections
            FROM pg_stat_activity
            WHERE datname = current_database()
            """
        )
        act_counts = cur.fetchone() or {}

        cur.execute(
            """
            SELECT
                COALESCE(SUM(seq_scan), 0)::bigint AS seq_scans,
                COALESCE(SUM(idx_scan), 0)::bigint AS idx_scans
            FROM pg_stat_user_tables
            """
        )
        scan_counts = cur.fetchone() or {}

    blks_hit = int(stat_db.get("blks_hit") or 0)
    blks_read = int(stat_db.get("blks_read") or 0)
    total_blks = blks_hit + blks_read
    cache_hit_ratio = round((blks_hit / total_blks) * 100.0, 2) if total_blks > 0 else 100.0

    xact_commit = int(stat_db.get("xact_commit") or 0)
    xact_rollback = int(stat_db.get("xact_rollback") or 0)

    tps = 0.0
    if prev_snapshot is not None:
        prev_total_xact = prev_snapshot.transactions_committed + prev_snapshot.transactions_rolled_back
        curr_total_xact = xact_commit + xact_rollback
        elapsed = (
            now - prev_snapshot.captured_at.replace(tzinfo=timezone.utc)
            if prev_snapshot.captured_at.tzinfo is None
            else now - prev_snapshot.captured_at
        ).total_seconds()
        if elapsed > 0 and curr_total_xact >= prev_total_xact:
            tps = round((curr_total_xact - prev_total_xact) / elapsed, 2)

    max_connections = max(1, int(base_info.get("max_connections") or 100))
    total_connections = int(act_counts.get("total_connections") or stat_db.get("numbackends") or 0)
    active_connections = int(act_counts.get("active_connections") or 0)
    idle_connections = int(act_counts.get("idle_connections") or 0)
    waiting_connections = int(act_counts.get("waiting_connections") or 0)
    connection_utilization_pct = round((total_connections / max_connections) * 100.0, 2)

    deadlocks = int(stat_db.get("deadlocks") or 0)
    seq_scans = int(scan_counts.get("seq_scans") or 0)
    idx_scans = int(scan_counts.get("idx_scans") or 0)

    health = compute_health_score(
        connection_utilization_pct=connection_utilization_pct,
        cache_hit_ratio=cache_hit_ratio,
        deadlocks=deadlocks,
        seq_scans=seq_scans,
        idx_scans=idx_scans,
    )

    summary = MetricsSummary(
        captured_at=now,
        db_size_bytes=int(base_info.get("db_size_bytes") or 0),
        total_connections=total_connections,
        active_connections=active_connections,
        idle_connections=idle_connections,
        waiting_connections=waiting_connections,
        max_connections=max_connections,
        connection_utilization_pct=connection_utilization_pct,
        cache_hit_ratio=cache_hit_ratio,
        transactions_committed=xact_commit,
        transactions_rolled_back=xact_rollback,
        tps=tps,
        deadlocks=deadlocks,
        tup_returned=int(stat_db.get("tup_returned") or 0),
        tup_fetched=int(stat_db.get("tup_fetched") or 0),
        tup_inserted=int(stat_db.get("tup_inserted") or 0),
        tup_updated=int(stat_db.get("tup_updated") or 0),
        tup_deleted=int(stat_db.get("tup_deleted") or 0),
        seq_scans=seq_scans,
        idx_scans=idx_scans,
        health=health,
    )

    server_info = {
        "pg_version": base_info.get("pg_version"),
        "server_version": base_info.get("server_version"),
        "postmaster_start_time": (
            base_info["postmaster_start_time"].isoformat() if base_info.get("postmaster_start_time") else None
        ),
        "stats_reset": (stat_db["stats_reset"].isoformat() if stat_db.get("stats_reset") else None),
    }
    return summary, server_info


def collect_connection_activity(
    pg_conn: psycopg.Connection,
    long_running_threshold_seconds: float = 5.0,
) -> ConnectionActivityResponse:
    now = datetime.now(timezone.utc)
    try:
        with pg_conn.cursor() as cur:
            cur.execute("SELECT current_setting('max_connections')::int AS max_connections")
            max_conn_row = cur.fetchone() or {}
            max_connections = int(max_conn_row.get("max_connections") or 100)

            cur.execute(
                """
                SELECT
                    pid,
                    usename AS username,
                    application_name,
                    COALESCE(host(client_addr), 'local') AS client_addr,
                    state,
                    wait_event_type,
                    wait_event,
                    GREATEST(
                        0,
                        EXTRACT(EPOCH FROM (clock_timestamp() - COALESCE(query_start, backend_start)))
                    )::float AS duration_seconds,
                    LEFT(COALESCE(query, ''), 400) AS query_preview
                FROM pg_stat_activity
                WHERE datname = current_database()
                ORDER BY
                    CASE WHEN state = 'active' THEN 0 ELSE 1 END,
                    duration_seconds DESC
                LIMIT 100
                """
            )
            rows = cur.fetchall()
    except Exception as exc:
        return ConnectionActivityResponse(
            captured_at=now,
            total_connections=0,
            active_connections=0,
            idle_connections=0,
            idle_in_transaction=0,
            waiting_connections=0,
            max_connections=100,
            long_running_queries_count=0,
            sessions=[],
            availability=FeatureAvailability(
                available=False,
                feature="pg_stat_activity",
                reason=redact_sensitive_text(str(exc)),
                setup_hint=(
                    "Grant pg_read_all_stats to the monitoring role to inspect active sessions across users."
                ),
            ),
        )

    sessions: List[ActiveSessionItem] = []
    active_count = 0
    idle_count = 0
    idle_tx_count = 0
    waiting_count = 0
    long_running = 0
    insufficient_privs = False

    for row in rows:
        state = row.get("state") or "unknown"
        if state == "active":
            active_count += 1
        elif state == "idle":
            idle_count += 1
        elif "idle in transaction" in state:
            idle_tx_count += 1

        if row.get("wait_event_type") and state == "active":
            waiting_count += 1

        duration = round(float(row.get("duration_seconds") or 0.0), 2)
        if state == "active" and duration >= long_running_threshold_seconds:
            long_running += 1

        preview = row.get("query_preview")
        if preview == "<insufficient privilege>":
            insufficient_privs = True

        sessions.append(
            ActiveSessionItem(
                pid=int(row["pid"]),
                username=row.get("username"),
                application_name=row.get("application_name"),
                client_addr=row.get("client_addr"),
                state=state,
                wait_event_type=row.get("wait_event_type"),
                wait_event=row.get("wait_event"),
                duration_seconds=duration,
                query_preview=preview,
            )
        )

    availability = FeatureAvailability(
        available=True,
        feature="pg_stat_activity",
        reason=(
            "Some session queries appear as <insufficient privilege> due to PostgreSQL role permissions"
            if insufficient_privs
            else None
        ),
        setup_hint=(
            "Grant pg_read_all_stats to the monitoring role to inspect query text for other database users."
            if insufficient_privs
            else None
        ),
    )

    return ConnectionActivityResponse(
        captured_at=now,
        total_connections=len(sessions),
        active_connections=active_count,
        idle_connections=idle_count,
        idle_in_transaction=idle_tx_count,
        waiting_connections=waiting_count,
        max_connections=max_connections,
        long_running_queries_count=long_running,
        sessions=sessions,
        availability=availability,
    )
