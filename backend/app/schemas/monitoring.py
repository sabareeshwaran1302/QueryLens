from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from app.schemas.alert import AlertEventResponse
from app.schemas.common import FeatureAvailability
from app.schemas.query import QueryStatItem


class HealthBreakdown(BaseModel):
    score: int
    status: str
    factors: List[str]


class MetricsSummary(BaseModel):
    captured_at: datetime
    db_size_bytes: int
    total_connections: int
    active_connections: int
    idle_connections: int
    waiting_connections: int
    max_connections: int
    connection_utilization_pct: float
    cache_hit_ratio: float
    transactions_committed: int
    transactions_rolled_back: int
    tps: float
    deadlocks: int
    tup_returned: int
    tup_fetched: int
    tup_inserted: int
    tup_updated: int
    tup_deleted: int
    seq_scans: int
    idx_scans: int
    health: HealthBreakdown


class ActiveSessionItem(BaseModel):
    pid: int
    username: Optional[str]
    application_name: Optional[str]
    client_addr: Optional[str]
    state: Optional[str]
    wait_event_type: Optional[str]
    wait_event: Optional[str]
    duration_seconds: float
    query_preview: Optional[str]


class ConnectionActivityResponse(BaseModel):
    captured_at: datetime
    total_connections: int
    active_connections: int
    idle_connections: int
    idle_in_transaction: int
    waiting_connections: int
    max_connections: int
    long_running_queries_count: int
    sessions: List[ActiveSessionItem]
    availability: FeatureAvailability


class SnapshotPoint(BaseModel):
    captured_at: datetime
    db_size_bytes: int
    active_connections: int
    idle_connections: int
    total_connections: int
    cache_hit_ratio: float
    tps: float
    health_score: int


class DashboardResponse(BaseModel):
    connection_id: str
    connection_name: str
    connection_status: str
    pg_version: Optional[str]
    database_name: str
    metrics: MetricsSummary
    recent_history: List[SnapshotPoint]
    top_slow_queries: List[QueryStatItem]
    top_expensive_queries: List[QueryStatItem]
    recent_alerts: List[AlertEventResponse]
    query_stats_availability: FeatureAvailability
    server_info: Dict[str, Any] = {}
