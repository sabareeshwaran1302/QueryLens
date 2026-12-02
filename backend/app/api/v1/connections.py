import uuid
from typing import List

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import (
    get_current_user,
    get_workspace_membership,
    resolve_active_workspace,
)
from app.models.connection import DatabaseConnection
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.connection import (
    ConnectionCreate,
    ConnectionResponse,
    ConnectionTestResult,
    ConnectionUpdate,
)
from app.services import connection_service

router = APIRouter(prefix="/connections", tags=["Database Connections"])


def _get_conn_with_role(
    connection_id: uuid.UUID,
    min_role: str,
    db: Session,
    current_user: User,
) -> DatabaseConnection:
    conn = db.get(DatabaseConnection, connection_id)
    if conn is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found")
    get_workspace_membership(db, conn.workspace_id, current_user.id, min_role=min_role)
    return conn


@router.get("", response_model=List[ConnectionResponse])
def list_connections(
    active_workspace: Workspace = Depends(resolve_active_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ConnectionResponse]:
    return connection_service.list_connections(db, active_workspace.id, current_user)


@router.post("", response_model=ConnectionResponse, status_code=status.HTTP_201_CREATED)
def create_connection(
    payload: ConnectionCreate,
    request: Request,
    active_workspace: Workspace = Depends(resolve_active_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConnectionResponse:
    target_ws = payload.workspace_id or active_workspace.id
    ip = request.client.host if request.client else None
    return connection_service.create_connection(db, target_ws, current_user, payload, ip_address=ip)


@router.get("/{connection_id}", response_model=ConnectionResponse)
def get_connection(
    connection_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConnectionResponse:
    conn = _get_conn_with_role(connection_id, "viewer", db, current_user)
    return ConnectionResponse.model_validate(conn)


@router.patch("/{connection_id}", response_model=ConnectionResponse)
def update_connection(
    connection_id: uuid.UUID,
    payload: ConnectionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConnectionResponse:
    conn = _get_conn_with_role(connection_id, "member", db, current_user)
    return connection_service.update_connection(db, conn, current_user, payload)


@router.delete("/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_connection(
    connection_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    conn = _get_conn_with_role(connection_id, "admin", db, current_user)
    connection_service.delete_connection(db, conn, current_user)


@router.post("/{connection_id}/test", response_model=ConnectionTestResult)
def test_connection(
    connection_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConnectionTestResult:
    conn = _get_conn_with_role(connection_id, "viewer", db, current_user)
    return connection_service.test_saved_connection(db, conn, current_user)
