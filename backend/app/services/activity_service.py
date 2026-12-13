from fastapi import HTTPException, status

from app.core.logging import redact_sensitive_text
from app.models.connection import DatabaseConnection
from app.monitoring.metrics import collect_connection_activity
from app.monitoring.pg_client import open_monitored_connection
from app.schemas.monitoring import ConnectionActivityResponse


def get_connection_activity(
    connection: DatabaseConnection,
    long_running_threshold_seconds: float = 5.0,
) -> ConnectionActivityResponse:
    try:
        with open_monitored_connection(connection) as pg_conn:
            return collect_connection_activity(
                pg_conn,
                long_running_threshold_seconds=long_running_threshold_seconds,
            )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to retrieve database activity: {redact_sensitive_text(str(exc))}",
        ) from exc
