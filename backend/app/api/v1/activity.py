import uuid

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_authorized_connection
from app.models.connection import DatabaseConnection
from app.schemas.monitoring import ConnectionActivityResponse
from app.services import activity_service

router = APIRouter(tags=["Database Activity"])


@router.get("/connections/{connection_id}/activity", response_model=ConnectionActivityResponse)
def get_activity(
    connection_id: uuid.UUID,
    long_running_seconds: float = Query(default=5.0, ge=0.5, le=3600.0),
    connection: DatabaseConnection = Depends(get_authorized_connection),
) -> ConnectionActivityResponse:
    return activity_service.get_connection_activity(
        connection,
        long_running_threshold_seconds=long_running_seconds,
    )


@router.get("/connections/{connection_id}/connections", response_model=ConnectionActivityResponse)
def get_active_connections(
    connection_id: uuid.UUID,
    long_running_seconds: float = Query(default=5.0, ge=0.5, le=3600.0),
    connection: DatabaseConnection = Depends(get_authorized_connection),
) -> ConnectionActivityResponse:
    return activity_service.get_connection_activity(
        connection,
        long_running_threshold_seconds=long_running_seconds,
    )
