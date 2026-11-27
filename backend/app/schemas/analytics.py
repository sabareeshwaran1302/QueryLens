from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class AnalyticsHistoryPoint(BaseModel):
    captured_at: datetime
    db_size_bytes: int
    total_connections: int
    active_connections: int
    idle_connections: int
    waiting_connections: int
    cache_hit_ratio: float
    tps: float
    deadlocks: int
    seq_scans: int
    idx_scans: int
    health_score: int


class AnalyticsHistoryResponse(BaseModel):
    connection_id: str
    period_hours: int
    points: List[AnalyticsHistoryPoint]


class RegressionItem(BaseModel):
    query_id: str
    query_text: str
    baseline_mean_ms: float
    current_mean_ms: float
    change_pct: float
    calls: int


class AnalyticsSummaryResponse(BaseModel):
    connection_id: str
    period_hours: int
    snapshot_count: int
    avg_cache_hit_ratio: float
    min_cache_hit_ratio: float
    avg_tps: float
    peak_active_connections: int
    db_size_start_bytes: int
    db_size_end_bytes: int
    db_size_growth_bytes: int
    avg_health_score: float
    regressions: List[RegressionItem]
    latest_captured_at: Optional[datetime]
