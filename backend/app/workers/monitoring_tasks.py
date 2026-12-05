import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.connection import DatabaseConnection
from app.models.monitoring_snapshot import MonitoringSnapshot
from app.monitoring.collector import collect_and_persist_snapshot
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="app.workers.monitoring_tasks.collect_connection_snapshot",
    bind=True,
    max_retries=3,
    default_retry_delay=10,
)
def collect_connection_snapshot(self, connection_id: str) -> dict:
    db = SessionLocal()
    try:
        conn = db.get(DatabaseConnection, uuid.UUID(connection_id))
        if conn is None or not conn.monitoring_enabled:
            return {"status": "skipped", "connection_id": connection_id}

        snapshot = collect_and_persist_snapshot(db, conn, include_indexes=True)
        if snapshot is None:
            raise RuntimeError(conn.last_error or "Snapshot collection returned empty result")
        return {
            "status": "ok",
            "connection_id": connection_id,
            "snapshot_id": str(snapshot.id),
            "health_score": snapshot.health_score,
        }
    except Exception as exc:
        logger.warning("Monitoring collection retry for connection %s: %s", connection_id, exc)
        countdown = min(60, (2**self.request.retries) * 5)
        raise self.retry(exc=exc, countdown=countdown) from exc
    finally:
        db.close()


@celery_app.task(name="app.workers.monitoring_tasks.dispatch_monitoring_sweep")
def dispatch_monitoring_sweep() -> dict:
    db = SessionLocal()
    dispatched = 0
    try:
        connections = list(
            db.scalars(select(DatabaseConnection).where(DatabaseConnection.monitoring_enabled.is_(True))).all()
        )
        now = datetime.now(timezone.utc)
        for conn in connections:
            latest_snap = db.scalar(
                select(MonitoringSnapshot)
                .where(MonitoringSnapshot.connection_id == conn.id)
                .order_by(MonitoringSnapshot.captured_at.desc())
                .limit(1)
            )
            if latest_snap is not None:
                captured = (
                    latest_snap.captured_at.replace(tzinfo=timezone.utc)
                    if latest_snap.captured_at.tzinfo is None
                    else latest_snap.captured_at
                )
                if now - captured < timedelta(seconds=max(10, conn.poll_interval_seconds - 5)):
                    continue

            collect_connection_snapshot.delay(str(conn.id))
            dispatched += 1

        return {"dispatched": dispatched}
    finally:
        db.close()
