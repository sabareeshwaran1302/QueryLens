import uuid
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

SSLMode = Literal["disable", "allow", "prefer", "require", "verify-ca", "verify-full"]


class ConnectionCreate(BaseModel):
    workspace_id: Optional[uuid.UUID] = None
    name: str = Field(min_length=2, max_length=120)
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(default=5432, ge=1, le=65535)
    database_name: str = Field(min_length=1, max_length=128)
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)
    ssl_mode: SSLMode = "prefer"
    monitoring_enabled: bool = True
    poll_interval_seconds: int = Field(default=60, ge=15, le=3600)

    @field_validator("host")
    @classmethod
    def sanitize_host(cls, value: str) -> str:
        cleaned = value.strip()
        if any(ch in cleaned for ch in (" ", "/", "\\", "@", "?")):
            raise ValueError("Host must be a valid hostname or IP address")
        return cleaned


class ConnectionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    host: Optional[str] = Field(default=None, min_length=1, max_length=255)
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    database_name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    username: Optional[str] = Field(default=None, min_length=1, max_length=128)
    password: Optional[str] = Field(default=None, min_length=1, max_length=256)
    ssl_mode: Optional[SSLMode] = None
    monitoring_enabled: Optional[bool] = None
    poll_interval_seconds: Optional[int] = Field(default=None, ge=15, le=3600)


class ConnectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    host: str
    port: int
    database_name: str
    username: str
    has_password: bool = True
    ssl_mode: str
    monitoring_enabled: bool
    poll_interval_seconds: int
    status: str
    pg_version: Optional[str]
    last_connected_at: Optional[datetime]
    last_error: Optional[str]
    created_at: datetime
    updated_at: datetime


class ConnectionTestResult(BaseModel):
    success: bool
    status: str
    pg_version: Optional[str] = None
    database_name: Optional[str] = None
    server_encoding: Optional[str] = None
    pg_stat_statements_available: bool = False
    pg_stat_statements_message: Optional[str] = None
    latency_ms: Optional[float] = None
    error: Optional[str] = None
