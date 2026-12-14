from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, resolve_active_workspace
from app.models.audit_log import AuditLog
from app.models.user import User
from app.models.workspace import Workspace

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


@router.get("")
def list_workspace_audit_logs(
    active_workspace: Workspace = Depends(resolve_active_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.workspace_id == active_workspace.id)
            .order_by(AuditLog.created_at.desc())
            .limit(50)
        ).all()
    )
    return [
        {
            "id": str(row.id),
            "action": row.action,
            "resource_type": row.resource_type,
            "resource_id": row.resource_id,
            "details": row.details_json,
            "ip_address": row.ip_address,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]
