import uuid
from typing import List

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import redact_sensitive_text
from app.models.connection import DatabaseConnection
from app.models.query_analysis import QueryAnalysis
from app.models.user import User
from app.monitoring.pg_client import open_monitored_connection
from app.monitoring.plan_analyzer import (
    UnsafeSQLError,
    analyze_execution_plan,
    execute_explain_plan,
    validate_read_only_sql,
)
from app.schemas.analyzer import (
    AnalysisResponse,
    AnalyzeRequest,
    FindingItem,
    PlanCompareRequest,
    PlanComparisonResponse,
    RecommendationItem,
)
from app.services.audit_service import record_audit_log

ESTIMATE_DISCLAIMER = (
    "EXPLAIN reports PostgreSQL planner cost units and row estimates, not measured wall-clock time. "
    "Actual execution times are shown only when EXPLAIN ANALYZE is explicitly confirmed."
)


def _to_analysis_response(record: QueryAnalysis) -> AnalysisResponse:
    root_node, _, _ = analyze_execution_plan(record.plan_json)
    return AnalysisResponse(
        id=record.id,
        connection_id=record.connection_id,
        sql_text=record.sql_text,
        execution_mode=record.execution_mode,
        estimated_startup_cost=record.estimated_startup_cost,
        estimated_total_cost=record.estimated_total_cost,
        estimated_rows=record.estimated_rows,
        actual_time_ms=record.actual_time_ms,
        actual_rows=record.actual_rows,
        root_node=root_node,
        plan_json=record.plan_json,
        findings=[FindingItem(**f) for f in record.findings_json],
        recommendations=[RecommendationItem(**r) for r in record.recommendations_json],
        disclaimer=ESTIMATE_DISCLAIMER,
        created_at=record.created_at,
    )


def run_sql_analysis(
    db: Session,
    connection: DatabaseConnection,
    user: User,
    payload: AnalyzeRequest,
) -> AnalysisResponse:
    if payload.run_analyze and not payload.confirm_execution:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="EXPLAIN ANALYZE executes the query and requires explicit confirm_execution=true",
        )

    try:
        cleaned_sql = validate_read_only_sql(payload.sql)
    except UnsafeSQLError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        with open_monitored_connection(connection) as pg_conn:
            plan_envelope = execute_explain_plan(
                pg_conn=pg_conn,
                sql_text=cleaned_sql,
                run_analyze=payload.run_analyze,
            )
    except UnsafeSQLError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"PostgreSQL EXPLAIN failed: {redact_sensitive_text(str(exc))}",
        ) from exc

    root_node, findings, recommendations = analyze_execution_plan(plan_envelope)

    record = QueryAnalysis(
        connection_id=connection.id,
        user_id=user.id,
        sql_text=cleaned_sql,
        execution_mode="explain_analyze" if payload.run_analyze else "explain",
        estimated_startup_cost=root_node.startup_cost,
        estimated_total_cost=root_node.total_cost,
        estimated_rows=root_node.plan_rows,
        actual_time_ms=root_node.actual_total_time_ms,
        actual_rows=root_node.actual_rows,
        plan_json=plan_envelope,
        findings_json=[f.model_dump() for f in findings],
        recommendations_json=[r.model_dump() for r in recommendations],
    )
    db.add(record)
    record_audit_log(
        db=db,
        action="analyzer.executed",
        resource_type="query_analysis",
        resource_id=str(record.id),
        user_id=user.id,
        workspace_id=connection.workspace_id,
        details={"mode": record.execution_mode},
    )
    db.commit()
    db.refresh(record)

    return AnalysisResponse(
        id=record.id,
        connection_id=record.connection_id,
        sql_text=record.sql_text,
        execution_mode=record.execution_mode,
        estimated_startup_cost=record.estimated_startup_cost,
        estimated_total_cost=record.estimated_total_cost,
        estimated_rows=record.estimated_rows,
        actual_time_ms=record.actual_time_ms,
        actual_rows=record.actual_rows,
        root_node=root_node,
        plan_json=record.plan_json,
        findings=findings,
        recommendations=recommendations,
        disclaimer=ESTIMATE_DISCLAIMER,
        created_at=record.created_at,
    )


def get_analysis_by_id(
    db: Session,
    connection: DatabaseConnection,
    analysis_id: uuid.UUID,
) -> AnalysisResponse:
    record = db.get(QueryAnalysis, analysis_id)
    if record is None or record.connection_id != connection.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis record not found")
    return _to_analysis_response(record)


def list_recent_analyses(db: Session, connection: DatabaseConnection) -> List[AnalysisResponse]:
    rows = list(
        db.scalars(
            select(QueryAnalysis)
            .where(QueryAnalysis.connection_id == connection.id)
            .order_by(QueryAnalysis.created_at.desc())
            .limit(20)
        ).all()
    )
    return [_to_analysis_response(row) for row in rows]


def compare_sql_plans(
    db: Session,
    connection: DatabaseConnection,
    user: User,
    payload: PlanCompareRequest,
) -> PlanComparisonResponse:
    left = run_sql_analysis(
        db,
        connection,
        user,
        AnalyzeRequest(sql=payload.left_sql, run_analyze=False, confirm_execution=False),
    )
    right = run_sql_analysis(
        db,
        connection,
        user,
        AnalyzeRequest(sql=payload.right_sql, run_analyze=False, confirm_execution=False),
    )
    cost_delta = round(right.estimated_total_cost - left.estimated_total_cost, 2)
    rows_delta = round(right.estimated_rows - left.estimated_rows, 2)
    cost_change_pct = (
        round((cost_delta / left.estimated_total_cost) * 100.0, 2) if left.estimated_total_cost > 0 else None
    )

    if cost_delta < 0:
        summary = f"Variant B lowers estimated planner cost by {abs(cost_delta):.2f} units."
    elif cost_delta > 0:
        summary = f"Variant B increases estimated planner cost by {cost_delta:.2f} units."
    else:
        summary = "Both query variants have identical estimated total planner cost."

    return PlanComparisonResponse(
        left=left,
        right=right,
        cost_delta=cost_delta,
        cost_change_pct=cost_change_pct,
        rows_delta=rows_delta,
        summary=summary,
    )
