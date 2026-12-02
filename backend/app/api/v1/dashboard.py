import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_authorized_connection
from app.models.connection import DatabaseConnection
from app.schemas.monitoring import DashboardResponse, MetricsSummary
from app.services import dashboard_service

router = APIRouter(tags=["Monitoring Dashboard"])


@router.get("/connections/{connection_id}/dashboard", response_model=DashboardResponse)
def get_dashboard(
    connection_id: uuid.UUID,
    refresh: bool = Query(default=True),
    connection: DatabaseConnection = Depends(get_authorized_connection),
    db: Session = Depends(get_db),
) -> DashboardResponse:
    return dashboard_service.get_dashboard_overview(db, connection, refresh_snapshot=refresh)


@router.get("/connections/{connection_id}/metrics", response_model=MetricsSummary)
def get_metrics(
    connection_id: uuid.UUID,
    connection: DatabaseConnection = Depends(get_authorized_connection),
    db: Session = Depends(get_db),
) -> MetricsSummary:
    return dashboard_service.get_live_metrics(db, connection)
