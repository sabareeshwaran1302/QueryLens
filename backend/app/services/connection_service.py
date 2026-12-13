import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_workspace_membership
from app.core.encryption import get_encryptor
from app.models.connection import DatabaseConnection
from app.models.user import User
from app.monitoring.pg_client import SSRFBlockedError, test_pg_credentials, validate_target_host
from app.schemas.connection import (
    ConnectionCreate,
    ConnectionResponse,
    ConnectionTestResult,
    ConnectionUpdate,
)
from app.services.audit_service import record_audit_log


def list_connections(db: Session, workspace_id: uuid.UUID, user: User) -> List[ConnectionResponse]:
    get_workspace_membership(db, workspace_id, user.id, min_role="viewer")
    rows = list(
        db.scalars(
            select(DatabaseConnection)
            .where(DatabaseConnection.workspace_id == workspace_id)
            .order_by(DatabaseConnection.created_at.desc())
        ).all()
    )
    return [ConnectionResponse.model_validate(item) for item in rows]


def create_connection(
    db: Session,
    workspace_id: uuid.UUID,
    user: User,
    payload: ConnectionCreate,
    ip_address: Optional[str] = None,
) -> ConnectionResponse:
    get_workspace_membership(db, workspace_id, user.id, min_role="member")

    try:
        validate_target_host(payload.host)
    except SSRFBlockedError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    existing = db.scalar(
        select(DatabaseConnection).where(
            DatabaseConnection.workspace_id == workspace_id,
            DatabaseConnection.name == payload.name.strip(),
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A connection with this name already exists in the workspace",
        )

    encryptor = get_encryptor()
    encrypted_pw = encryptor.encrypt(payload.password)

    conn = DatabaseConnection(
        workspace_id=workspace_id,
        name=payload.name.strip(),
        host=payload.host.strip(),
        port=payload.port,
        database_name=payload.database_name.strip(),
        username=payload.username.strip(),
        encrypted_password=encrypted_pw,
        ssl_mode=payload.ssl_mode,
        monitoring_enabled=payload.monitoring_enabled,
        poll_interval_seconds=payload.poll_interval_seconds,
        status="pending",
        created_by=user.id,
    )
    db.add(conn)
    db.flush()

    record_audit_log(
        db=db,
        action="connection.created",
        resource_type="database_connection",
        resource_id=str(conn.id),
        user_id=user.id,
        workspace_id=workspace_id,
        details={"name": conn.name, "host": conn.host, "port": conn.port, "ssl_mode": conn.ssl_mode},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(conn)
    return ConnectionResponse.model_validate(conn)


def update_connection(
    db: Session,
    connection: DatabaseConnection,
    user: User,
    payload: ConnectionUpdate,
) -> ConnectionResponse:
    if payload.host is not None:
        try:
            validate_target_host(payload.host)
        except SSRFBlockedError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        connection.host = payload.host.strip()

    if payload.name is not None:
        new_name = payload.name.strip()
        duplicate = db.scalar(
            select(DatabaseConnection).where(
                DatabaseConnection.workspace_id == connection.workspace_id,
                DatabaseConnection.name == new_name,
                DatabaseConnection.id != connection.id,
            )
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A connection with this name already exists in the workspace",
            )
        connection.name = new_name
    if payload.port is not None:
        connection.port = payload.port
    if payload.database_name is not None:
        connection.database_name = payload.database_name.strip()
    if payload.username is not None:
        connection.username = payload.username.strip()
    if payload.password is not None:
        connection.encrypted_password = get_encryptor().encrypt(payload.password)
    if payload.ssl_mode is not None:
        connection.ssl_mode = payload.ssl_mode
    if payload.monitoring_enabled is not None:
        connection.monitoring_enabled = payload.monitoring_enabled
        if not payload.monitoring_enabled:
            connection.status = "paused"
        elif connection.status == "paused":
            connection.status = "pending"
    if payload.poll_interval_seconds is not None:
        connection.poll_interval_seconds = payload.poll_interval_seconds

    target_changed = any(
        value is not None
        for value in (
            payload.host,
            payload.port,
            payload.database_name,
            payload.username,
            payload.password,
            payload.ssl_mode,
        )
    )
    if target_changed and connection.status == "connected":
        connection.status = "pending"

    record_audit_log(
        db=db,
        action="connection.updated",
        resource_type="database_connection",
        resource_id=str(connection.id),
        user_id=user.id,
        workspace_id=connection.workspace_id,
    )
    db.commit()
    db.refresh(connection)
    return ConnectionResponse.model_validate(connection)


def delete_connection(db: Session, connection: DatabaseConnection, user: User) -> None:
    record_audit_log(
        db=db,
        action="connection.deleted",
        resource_type="database_connection",
        resource_id=str(connection.id),
        user_id=user.id,
        workspace_id=connection.workspace_id,
        details={"name": connection.name},
    )
    db.delete(connection)
    db.commit()


def test_saved_connection(
    db: Session,
    connection: DatabaseConnection,
    user: User,
) -> ConnectionTestResult:
    encryptor = get_encryptor()
    plaintext_password = encryptor.decrypt(connection.encrypted_password)
    result = test_pg_credentials(
        host=connection.host,
        port=connection.port,
        database_name=connection.database_name,
        username=connection.username,
        password=plaintext_password,
        ssl_mode=connection.ssl_mode,
    )

    if result.success:
        connection.status = "connected"
        connection.pg_version = result.pg_version
        connection.last_connected_at = datetime.now(timezone.utc)
        connection.last_error = None
    else:
        connection.status = "error"
        connection.last_error = result.error

    record_audit_log(
        db=db,
        action="connection.tested",
        resource_type="database_connection",
        resource_id=str(connection.id),
        user_id=user.id,
        workspace_id=connection.workspace_id,
        details={"success": result.success},
    )
    db.commit()
    return result
