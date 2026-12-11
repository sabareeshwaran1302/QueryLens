import uuid
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class AnalyzeRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=20000)
    run_analyze: bool = False
    confirm_execution: bool = False


class FindingItem(BaseModel):
    severity: Literal["info", "warning", "critical"]
    title: str
    detail: str
    node_type: Optional[str] = None
    relation_name: Optional[str] = None


class RecommendationItem(BaseModel):
    title: str
    rationale: str
    suggested_sql: Optional[str] = None
    caveat: str


class PlanNode(BaseModel):
    node_id: str
    node_type: str
    relation_name: Optional[str] = None
    alias: Optional[str] = None
    index_name: Optional[str] = None
    join_type: Optional[str] = None
    startup_cost: float = 0.0
    total_cost: float = 0.0
    plan_rows: float = 0.0
    plan_width: int = 0
    actual_startup_time_ms: Optional[float] = None
    actual_total_time_ms: Optional[float] = None
    actual_rows: Optional[float] = None
    actual_loops: Optional[int] = None
    shared_hit_blocks: Optional[int] = None
    shared_read_blocks: Optional[int] = None
    filter_condition: Optional[str] = None
    index_cond: Optional[str] = None
    sort_key: Optional[List[str]] = None
    is_expensive: bool = False
    warnings: List[str] = []
    children: List["PlanNode"] = []


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    connection_id: uuid.UUID
    sql_text: str
    execution_mode: str
    estimated_startup_cost: float
    estimated_total_cost: float
    estimated_rows: float
    actual_time_ms: Optional[float]
    actual_rows: Optional[float]
    root_node: PlanNode
    plan_json: Dict[str, Any]
    findings: List[FindingItem]
    recommendations: List[RecommendationItem]
    disclaimer: str
    created_at: datetime


class PlanCompareRequest(BaseModel):
    left_sql: str = Field(min_length=1, max_length=20000)
    right_sql: str = Field(min_length=1, max_length=20000)


class PlanComparisonResponse(BaseModel):
    left: AnalysisResponse
    right: AnalysisResponse
    cost_delta: float
    cost_change_pct: Optional[float]
    rows_delta: float
    summary: str
