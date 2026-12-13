import re
import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_workspace_membership
from app.models.connection import DatabaseConnection
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember
from app.schemas.workspace import (
    WorkspaceCreate,
    WorkspaceDetailResponse,
    WorkspaceMemberAdd,
    WorkspaceMemberResponse,
    WorkspaceMemberUpdate,
    WorkspaceResponse,
    WorkspaceUpdate,
)
from app.services.audit_service import record_audit_log


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    return f"{base}-{uuid.uuid4().hex[:6]}"


def list_user_workspaces(db: Session, user: User) -> List[WorkspaceResponse]:
    rows = db.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user.id)
        .order_by(Workspace.created_at.asc())
    ).all()

    results: List[WorkspaceResponse] = []
    for ws, role in rows:
        member_count = (
            db.scalar(select(func.count(WorkspaceMember.id)).where(WorkspaceMember.workspace_id == ws.id)) or 0
        )
        connection_count = (
            db.scalar(select(func.count(DatabaseConnection.id)).where(DatabaseConnection.workspace_id == ws.id))
            or 0
        )
        results.append(
            WorkspaceResponse(
                id=ws.id,
                name=ws.name,
                slug=ws.slug,
                description=ws.description,
                owner_id=ws.owner_id,
                role=role,
                member_count=int(member_count),
                connection_count=int(connection_count),
                created_at=ws.created_at,
                updated_at=ws.updated_at,
            )
        )
    return results


def create_workspace(
    db: Session,
    user: User,
    payload: WorkspaceCreate,
    ip_address: Optional[str] = None,
) -> WorkspaceResponse:
    workspace = Workspace(
        name=payload.name.strip(),
        slug=_slugify(payload.name),
        description=payload.description,
        owner_id=user.id,
    )
    db.add(workspace)
    db.flush()

    db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="owner"))
    record_audit_log(
        db=db,
        action="workspace.created",
        resource_type="workspace",
        resource_id=str(workspace.id),
        user_id=user.id,
        workspace_id=workspace.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(workspace)

    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        slug=workspace.slug,
        description=workspace.description,
        owner_id=workspace.owner_id,
        role="owner",
        member_count=1,
        connection_count=0,
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
    )


def get_workspace_detail(db: Session, workspace_id: uuid.UUID, user: User) -> WorkspaceDetailResponse:
    membership = get_workspace_membership(db, workspace_id, user.id, min_role="viewer")
    ws = db.get(Workspace, workspace_id)
    if ws is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")

    member_rows = db.execute(
        select(WorkspaceMember, User)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.created_at.asc())
    ).all()

    members = [
        WorkspaceMemberResponse(
            id=m.id,
            user_id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=m.role,
            created_at=m.created_at,
        )
        for m, u in member_rows
    ]
    conn_count = (
        db.scalar(select(func.count(DatabaseConnection.id)).where(DatabaseConnection.workspace_id == ws.id)) or 0
    )

    return WorkspaceDetailResponse(
        id=ws.id,
        name=ws.name,
        slug=ws.slug,
        description=ws.description,
        owner_id=ws.owner_id,
        role=membership.role,
        member_count=len(members),
        connection_count=int(conn_count),
        created_at=ws.created_at,
        updated_at=ws.updated_at,
        members=members,
    )


def update_workspace(
    db: Session,
    workspace_id: uuid.UUID,
    user: User,
    payload: WorkspaceUpdate,
) -> WorkspaceDetailResponse:
    get_workspace_membership(db, workspace_id, user.id, min_role="admin")
    ws = db.get(Workspace, workspace_id)
    if ws is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")

    if payload.name is not None:
        ws.name = payload.name.strip()
    if payload.description is not None:
        ws.description = payload.description
    record_audit_log(
        db=db,
        action="workspace.updated",
        resource_type="workspace",
        resource_id=str(ws.id),
        user_id=user.id,
        workspace_id=ws.id,
    )
    db.commit()
    return get_workspace_detail(db, workspace_id, user)


def delete_workspace(db: Session, workspace_id: uuid.UUID, user: User) -> None:
    get_workspace_membership(db, workspace_id, user.id, min_role="owner")
    ws = db.get(Workspace, workspace_id)
    if ws is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")

    total_owned = db.scalar(select(func.count(WorkspaceMember.id)).where(WorkspaceMember.user_id == user.id)) or 0
    if total_owned <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your only remaining workspace",
        )
    record_audit_log(
        db=db,
        action="workspace.deleted",
        resource_type="workspace",
        resource_id=str(ws.id),
        user_id=user.id,
        details={"name": ws.name},
    )
    db.delete(ws)
    db.commit()


def add_workspace_member(
    db: Session,
    workspace_id: uuid.UUID,
    actor: User,
    payload: WorkspaceMemberAdd,
) -> WorkspaceMemberResponse:
    membership = get_workspace_membership(db, workspace_id, actor.id, min_role="admin")
    if payload.role == "admin" and membership.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a workspace owner can grant the admin role",
        )
    target = db.scalar(select(User).where(User.email == payload.email.strip().lower()))
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No QueryLens user found with that email",
        )
    existing = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == target.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this workspace",
        )

    member = WorkspaceMember(workspace_id=workspace_id, user_id=target.id, role=payload.role)
    db.add(member)
    record_audit_log(
        db=db,
        action="workspace.member_added",
        resource_type="workspace_member",
        resource_id=str(target.id),
        user_id=actor.id,
        workspace_id=workspace_id,
        details={"role": payload.role, "target_email": target.email},
    )
    db.commit()
    db.refresh(member)

    return WorkspaceMemberResponse(
        id=member.id,
        user_id=target.id,
        email=target.email,
        full_name=target.full_name,
        role=member.role,
        created_at=member.created_at,
    )


def update_workspace_member_role(
    db: Session,
    workspace_id: uuid.UUID,
    member_id: uuid.UUID,
    actor: User,
    payload: WorkspaceMemberUpdate,
) -> WorkspaceMemberResponse:
    get_workspace_membership(db, workspace_id, actor.id, min_role="owner")
    member = db.get(WorkspaceMember, member_id)
    if member is None or member.workspace_id != workspace_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace member not found")
    if member.role == "owner":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Workspace owner role cannot be downgraded",
        )
    member.role = payload.role
    db.commit()
    user = db.get(User, member.user_id)
    return WorkspaceMemberResponse(
        id=member.id,
        user_id=member.user_id,
        email=user.email,
        full_name=user.full_name,
        role=member.role,
        created_at=member.created_at,
    )
