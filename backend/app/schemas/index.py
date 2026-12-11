from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from app.schemas.common import FeatureAvailability


class IndexStatItem(BaseModel):
    schema_name: str
    table_name: str
    index_name: str
    index_type: str
    index_size_bytes: int
    idx_scan: int
    idx_tup_read: int
    idx_tup_fetch: int
    is_unique: bool
    is_primary: bool
    table_seq_scan: int
    table_idx_scan: int
    table_live_tuples: int
    observation_note: Optional[str] = None


class IndexRecommendationItem(BaseModel):
    schema_name: str
    table_name: str
    category: str
    severity: str
    title: str
    rationale: str
    suggested_sql: Optional[str] = None
    caveat: str


class IndexAnalysisResponse(BaseModel):
    captured_at: datetime
    indexes: List[IndexStatItem]
    recommendations: List[IndexRecommendationItem]
    stats_reset_at: Optional[datetime] = None
    availability: FeatureAvailability
