from fastapi import HTTPException, status

from app.core.logging import redact_sensitive_text
from app.models.connection import DatabaseConnection
from app.monitoring.index_collector import collect_index_analysis
from app.monitoring.pg_client import open_monitored_connection
from app.schemas.index import IndexAnalysisResponse


def get_index_analysis(connection: DatabaseConnection) -> IndexAnalysisResponse:
    try:
        with open_monitored_connection(connection) as pg_conn:
            return collect_index_analysis(pg_conn)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to retrieve index statistics: {redact_sensitive_text(str(exc))}",
        ) from exc
