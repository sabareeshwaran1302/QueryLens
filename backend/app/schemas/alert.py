import uuid
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

AlertMetricType = Literal[
    "connection_utilization_pct",
    "active_connections",
    "cache_hit_ratio_below",
    "query_mean_time_ms",
    "database_size_gb",
    "long_running_query_seconds",
]
AlertSeverity = Literal["info", "warning", "critical"]


class AlertCreate(BaseModel):
    workspace_id: Optional[uuid.UUID] = None
    connection_id: Optional[uuid.UUID] = None
    name: str = Field(min_length=2, max_length=120)
    metric_type: AlertMetricType
    threshold_value: float = Field(gt=0)
    severity: AlertSeverity = "warning"
    is_enabled: bool = True


class AlertUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    threshold_value: Optional[float] = Field(default=None, gt=0)
    severity: Optional[AlertSeverity] = None
    is_enabled: Optional[bool] = None


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    connection_id: Optional[uuid.UUID]
    name: str
    metric_type: str
    threshold_value: float
    severity: str
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class AlertEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    alert_id: uuid.UUID
    connection_id: uuid.UUID
    alert_name: Optional[str] = None
    connection_name: Optional[str] = None
    severity: str
    status: str
    metric_value: float
    threshold_value: float
    message: str
    triggered_at: datetime
    resolved_at: Optional[datetime]
