import uuid
from typing import List

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, resolve_active_workspace
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.report import ReportCreateRequest, ReportResponse
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=List[ReportResponse])
def list_reports(
    active_workspace: Workspace = Depends(resolve_active_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ReportResponse]:
    return report_service.list_reports(db, active_workspace.id, current_user)


@router.post("", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreateRequest,
    active_workspace: Workspace = Depends(resolve_active_workspace),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportResponse:
    return report_service.create_report(db, active_workspace.id, current_user, payload)


@router.get("/{report_id}/download")
def download_report(
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    report = report_service.get_report_file(db, report_id, current_user)
    media_type = "text/csv" if report.format == "csv" else "application/pdf"
    filename = f"querylens-report-{report.id}.{report.format}"
    return FileResponse(path=report.file_path, media_type=media_type, filename=filename)
