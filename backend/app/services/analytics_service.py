from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.connection import DatabaseConnection
from app.models.monitoring_snapshot import MonitoringSnapshot
from app.models.query_statistics import QueryStatistic
from app.schemas.analytics import (
    AnalyticsHistoryPoint,
    AnalyticsHistoryResponse,
    AnalyticsSummaryResponse,
    RegressionItem,
)


def get_analytics_history(
    db: Session,
    connection: DatabaseConnection,
    period_hours: int = 24,
) -> AnalyticsHistoryResponse:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=period_hours)
    snapshots = list(
        db.scalars(
            select(MonitoringSnapshot)
            .where(
                MonitoringSnapshot.connection_id == connection.id,
                MonitoringSnapshot.captured_at >= cutoff,
            )
            .order_by(MonitoringSnapshot.captured_at.asc())
            .limit(1000)
        ).all()
    )

    points = [
        AnalyticsHistoryPoint(
            captured_at=s.captured_at,
            db_size_bytes=s.db_size_bytes,
            total_connections=s.total_connections,
            active_connections=s.active_connections,
            idle_connections=s.idle_connections,
            waiting_connections=s.waiting_connections,
            cache_hit_ratio=s.cache_hit_ratio,
            tps=s.tps,
            deadlocks=s.deadlocks,
            seq_scans=s.seq_scans,
            idx_scans=s.idx_scans,
            health_score=s.health_score,
        )
        for s in snapshots
    ]
    return AnalyticsHistoryResponse(
        connection_id=str(connection.id),
        period_hours=period_hours,
        points=points,
    )


def get_analytics_summary(
    db: Session,
    connection: DatabaseConnection,
    period_hours: int = 24,
) -> AnalyticsSummaryResponse:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=period_hours)
    snapshots = list(
        db.scalars(
            select(MonitoringSnapshot)
            .where(
                MonitoringSnapshot.connection_id == connection.id,
                MonitoringSnapshot.captured_at >= cutoff,
            )
            .order_by(MonitoringSnapshot.captured_at.asc())
        ).all()
    )

    if not snapshots:
        return AnalyticsSummaryResponse(
            connection_id=str(connection.id),
            period_hours=period_hours,
            snapshot_count=0,
            avg_cache_hit_ratio=0.0,
            min_cache_hit_ratio=0.0,
            avg_tps=0.0,
            peak_active_connections=0,
            db_size_start_bytes=0,
            db_size_end_bytes=0,
            db_size_growth_bytes=0,
            avg_health_score=0.0,
            regressions=[],
            latest_captured_at=None,
        )

    count = len(snapshots)
    avg_cache = round(sum(s.cache_hit_ratio for s in snapshots) / count, 2)
    min_cache = round(min(s.cache_hit_ratio for s in snapshots), 2)
    avg_tps = round(sum(s.tps for s in snapshots) / count, 2)
    peak_active = max(s.active_connections for s in snapshots)
    avg_health = round(sum(s.health_score for s in snapshots) / count, 1)

    start_size = snapshots[0].db_size_bytes
    end_size = snapshots[-1].db_size_bytes

    # Regression detection across persisted query statistics
    stat_rows = list(
        db.scalars(
            select(QueryStatistic)
            .where(
                QueryStatistic.connection_id == connection.id,
                QueryStatistic.captured_at >= cutoff,
            )
            .order_by(QueryStatistic.captured_at.asc())
        ).all()
    )

    by_query = defaultdict(list)
    for row in stat_rows:
        by_query[row.query_id].append(row)

    regressions: List[RegressionItem] = []
    for query_id, entries in by_query.items():
        if len(entries) < 2:
            continue
        baseline = entries[0].mean_exec_time_ms
        current = entries[-1].mean_exec_time_ms
        if baseline > 1.0 and current > baseline * 1.25:
            change_pct = round(((current - baseline) / baseline) * 100.0, 1)
            regressions.append(
                RegressionItem(
                    query_id=query_id,
                    query_text=entries[-1].query_text,
                    baseline_mean_ms=round(baseline, 3),
                    current_mean_ms=round(current, 3),
                    change_pct=change_pct,
                    calls=entries[-1].calls,
                )
            )

    regressions.sort(key=lambda r: r.change_pct, reverse=True)

    return AnalyticsSummaryResponse(
        connection_id=str(connection.id),
        period_hours=period_hours,
        snapshot_count=count,
        avg_cache_hit_ratio=avg_cache,
        min_cache_hit_ratio=min_cache,
        avg_tps=avg_tps,
        peak_active_connections=peak_active,
        db_size_start_bytes=start_size,
        db_size_end_bytes=end_size,
        db_size_growth_bytes=end_size - start_size,
        avg_health_score=avg_health,
        regressions=regressions[:10],
        latest_captured_at=snapshots[-1].captured_at,
    )
