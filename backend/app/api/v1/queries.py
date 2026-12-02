import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_authorized_connection
from app.models.connection import DatabaseConnection
from app.schemas.query import QueryDetailResponse, QueryStatsListResponse
from app.services import query_service

router = APIRouter(tags=["Query Performance"])


@router.get("/connections/{connection_id}/queries", response_model=QueryStatsListResponse)
def list_queries(
    connection_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    sort_by: str = Query(default="total_exec_time_ms"),
    sort_dir: str = Query(default="desc"),
    search: Optional[str] = Query(default=None, max_length=200),
    connection: DatabaseConnection = Depends(get_authorized_connection),
) -> QueryStatsListResponse:
    return query_service.list_query_statistics(
        connection=connection,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_dir=sort_dir,
        search=search,
    )


@router.get("/connections/{connection_id}/queries/top-slow", response_model=QueryStatsListResponse)
def top_slow_queries(
    connection_id: uuid.UUID,
    limit: int = Query(default=10, ge=1, le=50),
    connection: DatabaseConnection = Depends(get_authorized_connection),
) -> QueryStatsListResponse:
    return query_service.list_query_statistics(
        connection=connection,
        page=1,
        page_size=limit,
        sort_by="mean_exec_time_ms",
        sort_dir="desc",
    )


@router.get(
    "/connections/{connection_id}/queries/top-expensive",
    response_model=QueryStatsListResponse,
)
def top_expensive_queries(
    connection_id: uuid.UUID,
    limit: int = Query(default=10, ge=1, le=50),
    connection: DatabaseConnection = Depends(get_authorized_connection),
) -> QueryStatsListResponse:
    return query_service.list_query_statistics(
        connection=connection,
        page=1,
        page_size=limit,
        sort_by="total_exec_time_ms",
        sort_dir="desc",
    )


@router.get("/connections/{connection_id}/queries/{query_id}", response_model=QueryDetailResponse)
def get_query_detail(
    connection_id: uuid.UUID,
    query_id: str,
    connection: DatabaseConnection = Depends(get_authorized_connection),
    db: Session = Depends(get_db),
) -> QueryDetailResponse:
    return query_service.get_query_detail(db, connection, query_id)
