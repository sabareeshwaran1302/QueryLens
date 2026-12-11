from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from app.schemas.common import FeatureAvailability


class QueryStatItem(BaseModel):
    query_id: str
    query_text: str
    calls: int
    total_exec_time_ms: float
    mean_exec_time_ms: float
    min_exec_time_ms: float
    max_exec_time_ms: float
    stddev_exec_time_ms: float
    rows: int
    shared_blks_hit: int
    shared_blks_read: int
    temp_blks_written: int
    cache_hit_pct: Optional[float] = None
    stats_reset_at: Optional[datetime] = None


class QueryStatsListResponse(BaseModel):
    items: List[QueryStatItem]
    total: int
    page: int
    page_size: int
    availability: FeatureAvailability
    aggregation_note: str = (
        "Statistics are aggregated from pg_stat_statements since the last statistics reset "
        "and do not represent individual query executions."
    )


class QueryTrendPoint(BaseModel):
    captured_at: datetime
    calls: int
    mean_exec_time_ms: float
    total_exec_time_ms: float


class QueryDetailResponse(BaseModel):
    stat: QueryStatItem
    history: List[QueryTrendPoint]
    regression_detected: bool
    regression_pct: Optional[float] = None
    availability: FeatureAvailability
