import uuid
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    get_authorized_connection,
    get_current_user,
    get_workspace_membership,
)
from app.models.connection import DatabaseConnection
from app.models.user import User
from app.schemas.analyzer import (
    AnalysisResponse,
    AnalyzeRequest,
    PlanCompareRequest,
    PlanComparisonResponse,
)
from app.services import analyzer_service

router = APIRouter(tags=["SQL Analyzer & Execution Plans"])


@router.post("/connections/{connection_id}/analyze", response_model=AnalysisResponse)
def analyze_sql(
    connection_id: uuid.UUID,
    payload: AnalyzeRequest,
    connection: DatabaseConnection = Depends(get_authorized_connection),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    get_workspace_membership(db, connection.workspace_id, current_user.id, min_role="member")
    return analyzer_service.run_sql_analysis(db, connection, current_user, payload)


@router.post("/connections/{connection_id}/explain", response_model=AnalysisResponse)
def explain_sql(
    connection_id: uuid.UUID,
    payload: AnalyzeRequest,
    connection: DatabaseConnection = Depends(get_authorized_connection),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    get_workspace_membership(db, connection.workspace_id, current_user.id, min_role="member")
    return analyzer_service.run_sql_analysis(db, connection, current_user, payload)


@router.post("/connections/{connection_id}/compare-plans", response_model=PlanComparisonResponse)
def compare_plans(
    connection_id: uuid.UUID,
    payload: PlanCompareRequest,
    connection: DatabaseConnection = Depends(get_authorized_connection),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlanComparisonResponse:
    get_workspace_membership(db, connection.workspace_id, current_user.id, min_role="member")
    return analyzer_service.compare_sql_plans(db, connection, current_user, payload)


@router.get("/connections/{connection_id}/analysis", response_model=List[AnalysisResponse])
def list_analyses(
    connection_id: uuid.UUID,
    connection: DatabaseConnection = Depends(get_authorized_connection),
    db: Session = Depends(get_db),
) -> List[AnalysisResponse]:
    return analyzer_service.list_recent_analyses(db, connection)


@router.get(
    "/connections/{connection_id}/analysis/{analysis_id}",
    response_model=AnalysisResponse,
)
def get_analysis(
    connection_id: uuid.UUID,
    analysis_id: uuid.UUID,
    connection: DatabaseConnection = Depends(get_authorized_connection),
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    return analyzer_service.get_analysis_by_id(db, connection, analysis_id)
