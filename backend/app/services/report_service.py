import csv
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from fastapi import HTTPException, status
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_workspace_membership
from app.models.alert import Alert, AlertEvent
from app.models.connection import DatabaseConnection
from app.models.query_statistics import QueryStatistic
from app.models.report import Report
from app.models.user import User
from app.schemas.report import ReportCreateRequest, ReportResponse
from app.services.analytics_service import get_analytics_summary
from app.services.audit_service import record_audit_log


def _format_bytes(size_bytes: int) -> str:
    if size_bytes >= 1024**3:
        return f"{size_bytes / (1024 ** 3):.2f} GB"
    if size_bytes >= 1024**2:
        return f"{size_bytes / (1024 ** 2):.2f} MB"
    if size_bytes >= 1024:
        return f"{size_bytes / 1024:.2f} KB"
    return f"{size_bytes} B"


def _write_csv_report(
    file_path: Path,
    connection: DatabaseConnection,
    summary: Dict[str, Any],
    top_queries: List[QueryStatistic],
    open_alerts: List[AlertEvent],
) -> None:
    with open(file_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["QueryLens PostgreSQL Performance Report"])
        writer.writerow(["Generated At (UTC)", datetime.now(timezone.utc).isoformat()])
        writer.writerow(["Connection Name", connection.name])
        writer.writerow(["Host", f"{connection.host}:{connection.port}"])
        writer.writerow(["Database", connection.database_name])
        writer.writerow(["PostgreSQL Version", connection.pg_version or "Unknown"])
        writer.writerow([])

        writer.writerow(["Summary Metric", "Value"])
        for key, val in summary.items():
            writer.writerow([key, val])
        writer.writerow([])

        writer.writerow(
            [
                "Query ID",
                "Calls",
                "Mean Exec Time (ms)",
                "Total Exec Time (ms)",
                "Rows",
                "Query Text",
            ]
        )
        for q in top_queries:
            writer.writerow(
                [
                    q.query_id,
                    q.calls,
                    round(q.mean_exec_time_ms, 3),
                    round(q.total_exec_time_ms, 3),
                    q.rows,
                    q.query_text.replace("\n", " ")[:300],
                ]
            )
        writer.writerow([])

        writer.writerow(["Alert Severity", "Status", "Message", "Triggered At"])
        for ev in open_alerts:
            writer.writerow([ev.severity, ev.status, ev.message, ev.triggered_at.isoformat()])


def _write_pdf_report(
    file_path: Path,
    title: str,
    connection: DatabaseConnection,
    summary: Dict[str, Any],
    top_queries: List[QueryStatistic],
    open_alerts: List[AlertEvent],
) -> None:
    doc = SimpleDocTemplate(str(file_path), pagesize=letter, leftMargin=36, rightMargin=36)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(title, styles["Title"]),
        Paragraph(
            f"Connection: <b>{connection.name}</b> "
            f"({connection.host}:{connection.port}/{connection.database_name})",
            styles["Normal"],
        ),
        Paragraph(
            f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} | "
            f"PostgreSQL: {connection.pg_version or 'Unknown'}",
            styles["Normal"],
        ),
        Spacer(1, 14),
        Paragraph("Performance Summary", styles["Heading2"]),
    ]

    summary_rows = [["Metric", "Value"]] + [[str(k), str(v)] for k, v in summary.items()]
    summary_table = Table(summary_rows, colWidths=[240, 280])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("Top Captured Queries", styles["Heading2"]))
    if top_queries:
        query_rows = [["Calls", "Mean (ms)", "Total (ms)", "SQL Preview"]]
        for q in top_queries[:10]:
            query_rows.append(
                [
                    str(q.calls),
                    f"{q.mean_exec_time_ms:.2f}",
                    f"{q.total_exec_time_ms:.2f}",
                    q.query_text.replace("\n", " ")[:75],
                ]
            )
        q_table = Table(query_rows, colWidths=[60, 75, 80, 305])
        q_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(q_table)
    else:
        elements.append(Paragraph("No query statistics captured in the selected window.", styles["Normal"]))

    elements.append(Spacer(1, 14))
    elements.append(Paragraph("Recent Alert Events", styles["Heading2"]))
    if open_alerts:
        alert_rows = [["Severity", "Status", "Message"]]
        for ev in open_alerts[:10]:
            alert_rows.append([ev.severity.upper(), ev.status, ev.message[:90]])
        a_table = Table(alert_rows, colWidths=[75, 65, 380])
        a_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(a_table)
    else:
        elements.append(Paragraph("No alert events recorded for this connection.", styles["Normal"]))

    doc.build(elements)


def create_report(
    db: Session,
    workspace_id: uuid.UUID,
    user: User,
    payload: ReportCreateRequest,
) -> ReportResponse:
    get_workspace_membership(db, workspace_id, user.id, min_role="member")
    connection = db.get(DatabaseConnection, payload.connection_id)
    if connection is None or connection.workspace_id != workspace_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connection not found in active workspace",
        )

    analytics = get_analytics_summary(db, connection, period_hours=payload.period_hours)

    # Deduplicate latest captured entry per query_id
    raw_queries = list(
        db.scalars(
            select(QueryStatistic)
            .where(QueryStatistic.connection_id == connection.id)
            .order_by(QueryStatistic.captured_at.desc(), QueryStatistic.total_exec_time_ms.desc())
            .limit(100)
        ).all()
    )
    seen_qids = set()
    top_queries: List[QueryStatistic] = []
    for q in raw_queries:
        if q.query_id not in seen_qids:
            seen_qids.add(q.query_id)
            top_queries.append(q)
    top_queries.sort(key=lambda x: x.total_exec_time_ms, reverse=True)

    alert_events = list(
        db.scalars(
            select(AlertEvent)
            .join(Alert, Alert.id == AlertEvent.alert_id)
            .where(AlertEvent.connection_id == connection.id)
            .order_by(AlertEvent.triggered_at.desc())
            .limit(20)
        ).all()
    )

    summary_dict: Dict[str, Any] = {
        "Period (Hours)": analytics.period_hours,
        "Snapshots Captured": analytics.snapshot_count,
        "Average Cache Hit Ratio": f"{analytics.avg_cache_hit_ratio:.2f}%",
        "Minimum Cache Hit Ratio": f"{analytics.min_cache_hit_ratio:.2f}%",
        "Average TPS": analytics.avg_tps,
        "Peak Active Connections": analytics.peak_active_connections,
        "Latest Database Size": _format_bytes(analytics.db_size_end_bytes),
        "Size Growth in Period": _format_bytes(max(0, analytics.db_size_growth_bytes)),
        "Average Health Score": f"{analytics.avg_health_score}/100",
        "Detected Regressions": len(analytics.regressions),
    }

    settings = get_settings()
    reports_dir = Path(settings.reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_id = uuid.uuid4()
    title = payload.title or f"{connection.name} Performance Report ({payload.period_hours}h)"
    ext = "csv" if payload.format == "csv" else "pdf"
    file_path = reports_dir / f"querylens-report-{report_id}.{ext}"

    if payload.format == "csv":
        _write_csv_report(file_path, connection, summary_dict, top_queries[:20], alert_events)
    else:
        _write_pdf_report(file_path, title, connection, summary_dict, top_queries[:20], alert_events)

    record = Report(
        id=report_id,
        workspace_id=workspace_id,
        connection_id=connection.id,
        created_by=user.id,
        title=title,
        format=payload.format,
        period_hours=payload.period_hours,
        file_path=str(file_path),
        summary_json=summary_dict,
    )
    db.add(record)
    record_audit_log(
        db=db,
        action="report.generated",
        resource_type="report",
        resource_id=str(report_id),
        user_id=user.id,
        workspace_id=workspace_id,
        details={"format": payload.format, "connection_id": str(connection.id)},
    )
    db.commit()
    db.refresh(record)
    return ReportResponse.model_validate(record)


def list_reports(db: Session, workspace_id: uuid.UUID, user: User) -> List[ReportResponse]:
    get_workspace_membership(db, workspace_id, user.id, min_role="viewer")
    rows = list(
        db.scalars(
            select(Report).where(Report.workspace_id == workspace_id).order_by(Report.created_at.desc()).limit(50)
        ).all()
    )
    return [ReportResponse.model_validate(r) for r in rows]


def get_report_file(db: Session, report_id: uuid.UUID, user: User) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    get_workspace_membership(db, report.workspace_id, user.id, min_role="viewer")
    if not os.path.exists(report.file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report file missing from storage")
    return report
