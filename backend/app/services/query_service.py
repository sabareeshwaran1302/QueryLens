from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import redact_sensitive_text
from app.models.connection import DatabaseConnection
from app.models.query_statistics import QueryStatistic
from app.monitoring.pg_client import open_monitored_connection
from app.monitoring.query_collector import collect_query_statistics
from app.schemas.query import QueryDetailResponse, QueryStatsListResponse, QueryTrendPoint


def list_query_statistics(
    connection: DatabaseConnection,
    page: int = 1,
    page_size: int = 25,
    sort_by: str = "total_exec_time_ms",
    sort_dir: str = "desc",
    search: Optional[str] = None,
) -> QueryStatsListResponse:
    try:
        with open_monitored_connection(connection) as pg_conn:
            items, total, availability = collect_query_statistics(
                pg_conn,
                page=page,
                page_size=page_size,
                sort_by=sort_by,
                sort_dir=sort_dir,
                search=search,
            )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to retrieve query statistics: {redact_sensitive_text(str(exc))}",
        ) from exc

    return QueryStatsListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        availability=availability,
    )


def get_query_detail(
    db: Session,
    connection: DatabaseConnection,
    query_id: str,
) -> QueryDetailResponse:
    try:
        with open_monitored_connection(connection) as pg_conn:
            items, _, availability = collect_query_statistics(
                pg_conn,
                page=1,
                page_size=200,
                sort_by="total_exec_time_ms",
            )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to inspect query details: {redact_sensitive_text(str(exc))}",
        ) from exc

    matched = next((item for item in items if item.query_id == query_id), None)
    if matched is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Query ID not found in current pg_stat_statements window",
        )

    history_rows = list(
        db.scalars(
            select(QueryStatistic)
            .where(
                QueryStatistic.connection_id == connection.id,
                QueryStatistic.query_id == query_id,
            )
            .order_by(QueryStatistic.captured_at.asc())
            .limit(100)
        ).all()
    )
    history = [
        QueryTrendPoint(
            captured_at=row.captured_at,
            calls=row.calls,
            mean_exec_time_ms=row.mean_exec_time_ms,
            total_exec_time_ms=row.total_exec_time_ms,
        )
        for row in history_rows
    ]

    regression_detected = False
    regression_pct: Optional[float] = None
    if len(history) >= 2 and history[0].mean_exec_time_ms > 0:
        baseline = history[0].mean_exec_time_ms
        current = matched.mean_exec_time_ms
        pct = ((current - baseline) / baseline) * 100.0
        regression_pct = round(pct, 1)
        regression_detected = pct >= 25.0

    return QueryDetailResponse(
        stat=matched,
        history=history,
        regression_detected=regression_detected,
        regression_pct=regression_pct,
        availability=availability,
    )
