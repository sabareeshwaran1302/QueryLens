from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import redact_sensitive_text
from app.models.alert import Alert, AlertEvent
from app.models.connection import DatabaseConnection
from app.models.index_analysis import IndexAnalysis
from app.models.monitoring_snapshot import MonitoringSnapshot
from app.models.query_statistics import QueryStatistic
from app.monitoring.index_collector import collect_index_analysis
from app.monitoring.metrics import collect_connection_activity, collect_database_metrics
from app.monitoring.pg_client import open_monitored_connection
from app.monitoring.query_collector import collect_query_statistics
from app.schemas.monitoring import MetricsSummary


def evaluate_alert_rules(
    db: Session,
    connection: DatabaseConnection,
    metrics: MetricsSummary,
    long_running_seconds: float,
    max_query_mean_ms: float,
) -> List[AlertEvent]:
    rules = list(
        db.scalars(
            select(Alert).where(
                Alert.workspace_id == connection.workspace_id,
                Alert.is_enabled.is_(True),
                (Alert.connection_id.is_(None)) | (Alert.connection_id == connection.id),
            )
        ).all()
    )

    triggered_events: List[AlertEvent] = []
    now = datetime.now(timezone.utc)
    dedupe_cutoff = now - timedelta(minutes=15)

    for rule in rules:
        breached = False
        observed_value = 0.0
        message = ""

        if rule.metric_type == "connection_utilization_pct":
            observed_value = metrics.connection_utilization_pct
            breached = observed_value >= rule.threshold_value
            message = (
                f"Connection utilization reached {observed_value:.1f}% "
                f"(threshold: {rule.threshold_value:.1f}%)"
            )
        elif rule.metric_type == "active_connections":
            observed_value = float(metrics.active_connections)
            breached = observed_value >= rule.threshold_value
            message = (
                f"Active connections reached {int(observed_value)} " f"(threshold: {int(rule.threshold_value)})"
            )
        elif rule.metric_type == "cache_hit_ratio_below":
            observed_value = metrics.cache_hit_ratio
            breached = observed_value < rule.threshold_value
            message = (
                f"Cache hit ratio dropped to {observed_value:.2f}% "
                f"(minimum threshold: {rule.threshold_value:.2f}%)"
            )
        elif rule.metric_type == "database_size_gb":
            observed_value = round(metrics.db_size_bytes / (1024**3), 3)
            breached = observed_value >= rule.threshold_value
            message = (
                f"Database size reached {observed_value:.2f} GB " f"(threshold: {rule.threshold_value:.2f} GB)"
            )
        elif rule.metric_type == "query_mean_time_ms":
            observed_value = max_query_mean_ms
            breached = observed_value >= rule.threshold_value
            message = (
                f"Top query mean execution time reached {observed_value:.1f} ms "
                f"(threshold: {rule.threshold_value:.1f} ms)"
            )
        elif rule.metric_type == "long_running_query_seconds":
            observed_value = long_running_seconds
            breached = observed_value >= rule.threshold_value
            message = (
                f"Long-running query active for {observed_value:.1f} s "
                f"(threshold: {rule.threshold_value:.1f} s)"
            )

        if not breached:
            continue

        existing_open = db.scalar(
            select(AlertEvent).where(
                AlertEvent.alert_id == rule.id,
                AlertEvent.connection_id == connection.id,
                AlertEvent.status == "open",
                AlertEvent.triggered_at >= dedupe_cutoff,
            )
        )
        if existing_open is not None:
            continue

        event = AlertEvent(
            alert_id=rule.id,
            connection_id=connection.id,
            severity=rule.severity,
            status="open",
            metric_value=observed_value,
            threshold_value=rule.threshold_value,
            message=message,
            triggered_at=now,
        )
        db.add(event)
        triggered_events.append(event)

    return triggered_events


def collect_and_persist_snapshot(
    db: Session,
    connection: DatabaseConnection,
    include_indexes: bool = True,
) -> Optional[MonitoringSnapshot]:
    """Collect real metrics, query stats, and evaluate alerts for one monitored connection."""
    prev_snapshot = db.scalar(
        select(MonitoringSnapshot)
        .where(MonitoringSnapshot.connection_id == connection.id)
        .order_by(MonitoringSnapshot.captured_at.desc())
        .limit(1)
    )

    try:
        with open_monitored_connection(connection) as pg_conn:
            metrics, server_info = collect_database_metrics(pg_conn, prev_snapshot=prev_snapshot)
            activity = collect_connection_activity(pg_conn)
            query_items, _, q_avail = collect_query_statistics(
                pg_conn,
                page=1,
                page_size=25,
                sort_by="mean_exec_time_ms",
            )
            index_data = collect_index_analysis(pg_conn) if include_indexes else None
    except Exception as exc:
        connection.status = "error"
        connection.last_error = redact_sensitive_text(str(exc))
        db.commit()
        return None

    now = metrics.captured_at
    connection.status = "connected"
    connection.pg_version = server_info.get("pg_version")
    connection.last_connected_at = now
    connection.last_error = None

    snapshot = MonitoringSnapshot(
        connection_id=connection.id,
        captured_at=now,
        db_size_bytes=metrics.db_size_bytes,
        total_connections=metrics.total_connections,
        active_connections=metrics.active_connections,
        idle_connections=metrics.idle_connections,
        waiting_connections=metrics.waiting_connections,
        max_connections=metrics.max_connections,
        cache_hit_ratio=metrics.cache_hit_ratio,
        transactions_committed=metrics.transactions_committed,
        transactions_rolled_back=metrics.transactions_rolled_back,
        tps=metrics.tps,
        deadlocks=metrics.deadlocks,
        tup_returned=metrics.tup_returned,
        tup_fetched=metrics.tup_fetched,
        tup_inserted=metrics.tup_inserted,
        tup_updated=metrics.tup_updated,
        tup_deleted=metrics.tup_deleted,
        seq_scans=metrics.seq_scans,
        idx_scans=metrics.idx_scans,
        health_score=metrics.health.score,
        metadata_json={
            "server_info": server_info,
            "health_factors": metrics.health.factors,
            "pg_stat_statements_available": q_avail.available,
        },
    )
    db.add(snapshot)

    max_mean_ms = 0.0
    if q_avail.available and query_items:
        for item in query_items:
            max_mean_ms = max(max_mean_ms, item.mean_exec_time_ms)
            db.add(
                QueryStatistic(
                    connection_id=connection.id,
                    captured_at=now,
                    query_id=item.query_id,
                    query_text=item.query_text,
                    calls=item.calls,
                    total_exec_time_ms=item.total_exec_time_ms,
                    mean_exec_time_ms=item.mean_exec_time_ms,
                    min_exec_time_ms=item.min_exec_time_ms,
                    max_exec_time_ms=item.max_exec_time_ms,
                    stddev_exec_time_ms=item.stddev_exec_time_ms,
                    rows=item.rows,
                    shared_blks_hit=item.shared_blks_hit,
                    shared_blks_read=item.shared_blks_read,
                    temp_blks_written=item.temp_blks_written,
                    stats_reset_at=item.stats_reset_at,
                )
            )

    if index_data and index_data.availability.available:
        for idx in index_data.indexes[:100]:
            db.add(
                IndexAnalysis(
                    connection_id=connection.id,
                    captured_at=now,
                    schema_name=idx.schema_name,
                    table_name=idx.table_name,
                    index_name=idx.index_name,
                    index_type=idx.index_type,
                    index_size_bytes=idx.index_size_bytes,
                    idx_scan=idx.idx_scan,
                    idx_tup_read=idx.idx_tup_read,
                    idx_tup_fetch=idx.idx_tup_fetch,
                    is_unique=idx.is_unique,
                    is_primary=idx.is_primary,
                    table_seq_scan=idx.table_seq_scan,
                    table_idx_scan=idx.table_idx_scan,
                    table_live_tuples=idx.table_live_tuples,
                    recommendation_note=idx.observation_note,
                )
            )

    max_session_duration = max(
        (s.duration_seconds for s in activity.sessions if s.state == "active"),
        default=0.0,
    )
    evaluate_alert_rules(
        db=db,
        connection=connection,
        metrics=metrics,
        long_running_seconds=max_session_duration,
        max_query_mean_ms=max_mean_ms,
    )

    db.commit()
    db.refresh(snapshot)
    return snapshot
