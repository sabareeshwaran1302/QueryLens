import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, resolve_active_workspace
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.alert import AlertCreate, AlertEventResponse, AlertResponse, AlertUpdate
from app.services import alert_service

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=List[AlertResponse])
def list_alerts(
    active_workspace: Workspace = Depends(resolve_active_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[AlertResponse]:
    return alert_service.list_alerts(db, active_workspace.id, current_user)


@router.post("", response_model=AlertResponse, status_code=status.HTTP_201_CREATED)
def create_alert(
    payload: AlertCreate,
    active_workspace: Workspace = Depends(resolve_active_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AlertResponse:
    target_ws = payload.workspace_id or active_workspace.id
    return alert_service.create_alert(db, target_ws, current_user, payload)


@router.get("/events", response_model=List[AlertEventResponse])
def list_alert_events(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    active_workspace: Workspace = Depends(resolve_active_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[AlertEventResponse]:
    return alert_service.list_alert_events(db, active_workspace.id, current_user, status_filter)


@router.post("/events/{event_id}/resolve", response_model=AlertEventResponse)
def resolve_event(
    event_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AlertEventResponse:
    return alert_service.resolve_alert_event(db, event_id, current_user)


@router.patch("/{alert_id}", response_model=AlertResponse)
def update_alert(
    alert_id: uuid.UUID,
    payload: AlertUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AlertResponse:
    return alert_service.update_alert(db, alert_id, current_user, payload)


@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert(
    alert_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    alert_service.delete_alert(db, alert_id, current_user)
