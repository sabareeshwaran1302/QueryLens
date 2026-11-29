from typing import List

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import redact_sensitive_text
from app.models.alert import Alert, AlertEvent
from app.models.connection import DatabaseConnection
from app.models.monitoring_snapshot import MonitoringSnapshot
from app.monitoring.collector import collect_and_persist_snapshot
from app.monitoring.metrics import collect_database_metrics
from app.monitoring.pg_client import open_monitored_connection
from app.monitoring.query_collector import collect_query_statistics
from app.schemas.alert import AlertEventResponse
from app.schemas.common import FeatureAvailability
from app.schemas.monitoring import DashboardResponse, MetricsSummary, SnapshotPoint


def get_live_metrics(db: Session, connection: DatabaseConnection) -> MetricsSummary:
    prev_snapshot = db.scalar(
        select(MonitoringSnapshot)
        .where(MonitoringSnapshot.connection_id == connection.id)
        .order_by(MonitoringSnapshot.captured_at.desc())
        .limit(1)
    )
    try:
        with open_monitored_connection(connection) as pg_conn:
            summary, _ = collect_database_metrics(pg_conn, prev_snapshot=prev_snapshot)
            return summary
    except Exception as exc:
        connection.status = "error"
        connection.last_error = redact_sensitive_text(str(exc))
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unable to query PostgreSQL metrics: {redact_sensitive_text(str(exc))}",
        ) from exc


def get_dashboard_overview(
    db: Session,
    connection: DatabaseConnection,
    refresh_snapshot: bool = True,
) -> DashboardResponse:
    prev_snapshot = db.scalar(
        select(MonitoringSnapshot)
        .where(MonitoringSnapshot.connection_id == connection.id)
        .order_by(MonitoringSnapshot.captured_at.desc())
        .limit(1)
    )

    if refresh_snapshot:
        collect_and_persist_snapshot(db, connection, include_indexes=False)

    try:
        with open_monitored_connection(connection) as pg_conn:
            metrics, server_info = collect_database_metrics(pg_conn, prev_snapshot=prev_snapshot)
            top_slow, _, q_avail = collect_query_statistics(
                pg_conn,
                page=1,
                page_size=5,
                sort_by="mean_exec_time_ms",
            )
            top_expensive = []
            if q_avail.available:
                top_expensive, _, _ = collect_query_statistics(
                    pg_conn,
                    page=1,
                    page_size=5,
                    sort_by="total_exec_time_ms",
                )
    except Exception as exc:
        connection.status = "error"
        connection.last_error = redact_sensitive_text(str(exc))
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to connect to monitored PostgreSQL database: {redact_sensitive_text(str(exc))}",
        ) from exc

    history_rows = list(
        db.scalars(
            select(MonitoringSnapshot)
            .where(MonitoringSnapshot.connection_id == connection.id)
            .order_by(MonitoringSnapshot.captured_at.desc())
            .limit(30)
        ).all()
    )
    history_points = [
        SnapshotPoint(
            captured_at=snap.captured_at,
            db_size_bytes=snap.db_size_bytes,
            active_connections=snap.active_connections,
            idle_connections=snap.idle_connections,
            total_connections=snap.total_connections,
            cache_hit_ratio=snap.cache_hit_ratio,
            tps=snap.tps,
            health_score=snap.health_score,
        )
        for snap in reversed(history_rows)
    ]

    alert_rows = db.execute(
        select(AlertEvent, Alert.name)
        .join(Alert, Alert.id == AlertEvent.alert_id)
        .where(AlertEvent.connection_id == connection.id)
        .order_by(AlertEvent.triggered_at.desc())
        .limit(8)
    ).all()

    recent_alerts: List[AlertEventResponse] = [
        AlertEventResponse(
            id=ev.id,
            alert_id=ev.alert_id,
            connection_id=ev.connection_id,
            alert_name=alert_name,
            connection_name=connection.name,
            severity=ev.severity,
            status=ev.status,
            metric_value=ev.metric_value,
            threshold_value=ev.threshold_value,
            message=ev.message,
            triggered_at=ev.triggered_at,
            resolved_at=ev.resolved_at,
        )
        for ev, alert_name in alert_rows
    ]

    return DashboardResponse(
        connection_id=str(connection.id),
        connection_name=connection.name,
        connection_status=connection.status,
        pg_version=server_info.get("pg_version") or connection.pg_version,
        database_name=connection.database_name,
        metrics=metrics,
        recent_history=history_points,
        top_slow_queries=top_slow,
        top_expensive_queries=top_expensive,
        recent_alerts=recent_alerts,
        query_stats_availability=q_avail
        if isinstance(q_avail, FeatureAvailability)
        else FeatureAvailability(available=False, feature="pg_stat_statements"),
        server_info=server_info,
    )
