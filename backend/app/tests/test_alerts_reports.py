from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.connection import DatabaseConnection
from app.models.monitoring_snapshot import MonitoringSnapshot
from app.monitoring.collector import evaluate_alert_rules
from app.schemas.monitoring import HealthBreakdown, MetricsSummary
from app.tests.conftest import register_and_login


def test_alert_generation_resolution_and_reports(client: TestClient, db_session: Session) -> None:
    auth = register_and_login(client, email="ops@example.com")
    headers = {"Authorization": f"Bearer {auth['access_token']}"}

    conn_resp = client.post(
        "/api/v1/connections",
        headers=headers,
        json={
            "name": "Ecommerce DB",
            "host": "localhost",
            "port": 5432,
            "database_name": "ecommerce",
            "username": "ql_monitor",
            "password": "Password123!",
        },
    )
    assert conn_resp.status_code == 201
    conn_id = conn_resp.json()["id"]

    # Create alert rule
    alert_resp = client.post(
        "/api/v1/alerts",
        headers=headers,
        json={
            "connection_id": conn_id,
            "name": "High Connection Utilization",
            "metric_type": "connection_utilization_pct",
            "threshold_value": 80.0,
            "severity": "critical",
        },
    )
    assert alert_resp.status_code == 201

    conn_obj = db_session.query(DatabaseConnection).first()
    assert conn_obj is not None

    metrics = MetricsSummary(
        captured_at=datetime.now(timezone.utc),
        db_size_bytes=512 * 1024 * 1024,
        total_connections=90,
        active_connections=45,
        idle_connections=45,
        waiting_connections=2,
        max_connections=100,
        connection_utilization_pct=90.0,
        cache_hit_ratio=97.5,
        transactions_committed=1000,
        transactions_rolled_back=5,
        tps=42.0,
        deadlocks=0,
        tup_returned=5000,
        tup_fetched=2000,
        tup_inserted=100,
        tup_updated=50,
        tup_deleted=10,
        seq_scans=10,
        idx_scans=500,
        health=HealthBreakdown(score=75, status="degraded", factors=["High connection utilization"]),
    )

    events = evaluate_alert_rules(
        db=db_session,
        connection=conn_obj,
        metrics=metrics,
        long_running_seconds=1.0,
        max_query_mean_ms=25.0,
    )
    db_session.commit()
    assert len(events) == 1

    # Deduplication prevents duplicate alert within 15m window
    events_dup = evaluate_alert_rules(
        db=db_session,
        connection=conn_obj,
        metrics=metrics,
        long_running_seconds=1.0,
        max_query_mean_ms=25.0,
    )
    assert len(events_dup) == 0

    listed_events = client.get("/api/v1/alerts/events", headers=headers).json()
    assert len(listed_events) == 1
    event_id = listed_events[0]["id"]

    resolved = client.post(f"/api/v1/alerts/events/{event_id}/resolve", headers=headers)
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"

    # Seed snapshot for analytics and export both CSV and PDF reports
    db_session.add(
        MonitoringSnapshot(
            connection_id=conn_obj.id,
            db_size_bytes=512 * 1024 * 1024,
            total_connections=90,
            active_connections=45,
            idle_connections=45,
            max_connections=100,
            cache_hit_ratio=97.5,
            tps=42.0,
            health_score=75,
        )
    )
    db_session.commit()

    for fmt in ("csv", "pdf"):
        rep = client.post(
            "/api/v1/reports",
            headers=headers,
            json={"connection_id": conn_id, "format": fmt, "period_hours": 24},
        )
        assert rep.status_code == 201, rep.text
        rep_id = rep.json()["id"]
        dl = client.get(f"/api/v1/reports/{rep_id}/download", headers=headers)
        assert dl.status_code == 200
        assert len(dl.content) > 100
