import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_authorized_connection
from app.models.connection import DatabaseConnection
from app.schemas.analytics import AnalyticsHistoryResponse, AnalyticsSummaryResponse
from app.services import analytics_service

router = APIRouter(tags=["Historical Analytics"])


@router.get(
    "/connections/{connection_id}/analytics/history",
    response_model=AnalyticsHistoryResponse,
)
def analytics_history(
    connection_id: uuid.UUID,
    period_hours: int = Query(default=24, ge=1, le=720),
    connection: DatabaseConnection = Depends(get_authorized_connection),
    db: Session = Depends(get_db),
) -> AnalyticsHistoryResponse:
    return analytics_service.get_analytics_history(db, connection, period_hours=period_hours)


@router.get(
    "/connections/{connection_id}/analytics/summary",
    response_model=AnalyticsSummaryResponse,
)
def analytics_summary(
    connection_id: uuid.UUID,
    period_hours: int = Query(default=24, ge=1, le=720),
    connection: DatabaseConnection = Depends(get_authorized_connection),
    db: Session = Depends(get_db),
) -> AnalyticsSummaryResponse:
    return analytics_service.get_analytics_summary(db, connection, period_hours=period_hours)
