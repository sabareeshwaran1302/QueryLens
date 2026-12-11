import uuid
from datetime import datetime
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ReportCreateRequest(BaseModel):
    connection_id: uuid.UUID
    title: Optional[str] = Field(default=None, max_length=180)
    format: Literal["csv", "pdf"] = "pdf"
    period_hours: int = Field(default=24, ge=1, le=720)


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    connection_id: uuid.UUID
    title: str
    format: str
    period_hours: int
    summary_json: Dict[str, Any]
    created_at: datetime
