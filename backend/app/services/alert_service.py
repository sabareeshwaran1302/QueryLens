import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_workspace_membership
from app.models.alert import Alert, AlertEvent
from app.models.connection import DatabaseConnection
from app.models.user import User
from app.schemas.alert import AlertCreate, AlertEventResponse, AlertResponse, AlertUpdate
from app.services.audit_service import record_audit_log


def list_alerts(db: Session, workspace_id: uuid.UUID, user: User) -> List[AlertResponse]:
    get_workspace_membership(db, workspace_id, user.id, min_role="viewer")
    rows = list(
        db.scalars(select(Alert).where(Alert.workspace_id == workspace_id).order_by(Alert.created_at.desc())).all()
    )
    return [AlertResponse.model_validate(r) for r in rows]


def create_alert(
    db: Session,
    workspace_id: uuid.UUID,
    user: User,
    payload: AlertCreate,
) -> AlertResponse:
    get_workspace_membership(db, workspace_id, user.id, min_role="member")
    if payload.connection_id is not None:
        conn = db.get(DatabaseConnection, payload.connection_id)
        if conn is None or conn.workspace_id != workspace_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target connection not found in workspace",
            )

    alert = Alert(
        workspace_id=workspace_id,
        connection_id=payload.connection_id,
        name=payload.name.strip(),
        metric_type=payload.metric_type,
        threshold_value=payload.threshold_value,
        severity=payload.severity,
        is_enabled=payload.is_enabled,
        created_by=user.id,
    )
    db.add(alert)
    db.flush()
    record_audit_log(
        db=db,
        action="alert.created",
        resource_type="alert",
        resource_id=str(alert.id),
        user_id=user.id,
        workspace_id=workspace_id,
    )
    db.commit()
    db.refresh(alert)
    return AlertResponse.model_validate(alert)


def update_alert(
    db: Session,
    alert_id: uuid.UUID,
    user: User,
    payload: AlertUpdate,
) -> AlertResponse:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert rule not found")
    get_workspace_membership(db, alert.workspace_id, user.id, min_role="member")

    if payload.name is not None:
        alert.name = payload.name.strip()
    if payload.threshold_value is not None:
        alert.threshold_value = payload.threshold_value
    if payload.severity is not None:
        alert.severity = payload.severity
    if payload.is_enabled is not None:
        alert.is_enabled = payload.is_enabled

    record_audit_log(
        db=db,
        action="alert.updated",
        resource_type="alert",
        resource_id=str(alert.id),
        user_id=user.id,
        workspace_id=alert.workspace_id,
    )
    db.commit()
    db.refresh(alert)
    return AlertResponse.model_validate(alert)


def delete_alert(db: Session, alert_id: uuid.UUID, user: User) -> None:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert rule not found")
    get_workspace_membership(db, alert.workspace_id, user.id, min_role="member")
    record_audit_log(
        db=db,
        action="alert.deleted",
        resource_type="alert",
        resource_id=str(alert.id),
        user_id=user.id,
        workspace_id=alert.workspace_id,
    )
    db.delete(alert)
    db.commit()


def list_alert_events(
    db: Session,
    workspace_id: uuid.UUID,
    user: User,
    status_filter: Optional[str] = None,
) -> List[AlertEventResponse]:
    get_workspace_membership(db, workspace_id, user.id, min_role="viewer")
    stmt = (
        select(AlertEvent, Alert.name, DatabaseConnection.name)
        .join(Alert, Alert.id == AlertEvent.alert_id)
        .join(DatabaseConnection, DatabaseConnection.id == AlertEvent.connection_id)
        .where(Alert.workspace_id == workspace_id)
    )
    if status_filter in {"open", "resolved"}:
        stmt = stmt.where(AlertEvent.status == status_filter)
    stmt = stmt.order_by(AlertEvent.triggered_at.desc()).limit(100)

    rows = db.execute(stmt).all()
    return [
        AlertEventResponse(
            id=ev.id,
            alert_id=ev.alert_id,
            connection_id=ev.connection_id,
            alert_name=alert_name,
            connection_name=conn_name,
            severity=ev.severity,
            status=ev.status,
            metric_value=ev.metric_value,
            threshold_value=ev.threshold_value,
            message=ev.message,
            triggered_at=ev.triggered_at,
            resolved_at=ev.resolved_at,
        )
        for ev, alert_name, conn_name in rows
    ]


def resolve_alert_event(
    db: Session,
    event_id: uuid.UUID,
    user: User,
) -> AlertEventResponse:
    event = db.get(AlertEvent, event_id)
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert event not found")

    alert = db.get(Alert, event.alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent alert rule not found")
    get_workspace_membership(db, alert.workspace_id, user.id, min_role="member")

    event.status = "resolved"
    event.resolved_at = datetime.now(timezone.utc)
    event.resolved_by = user.id
    db.commit()
    db.refresh(event)

    conn = db.get(DatabaseConnection, event.connection_id)
    return AlertEventResponse(
        id=event.id,
        alert_id=event.alert_id,
        connection_id=event.connection_id,
        alert_name=alert.name,
        connection_name=conn.name if conn else None,
        severity=event.severity,
        status=event.status,
        metric_value=event.metric_value,
        threshold_value=event.threshold_value,
        message=event.message,
        triggered_at=event.triggered_at,
        resolved_at=event.resolved_at,
    )
