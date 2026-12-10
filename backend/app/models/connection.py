import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class DatabaseConnection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "database_connections"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_workspace_connection_name"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    host: Mapped[str] = mapped_column(String(255), nullable=False)
    port: Mapped[int] = mapped_column(Integer, default=5432, nullable=False)
    database_name: Mapped[str] = mapped_column(String(128), nullable=False)
    username: Mapped[str] = mapped_column(String(128), nullable=False)
    encrypted_password: Mapped[str] = mapped_column(Text, nullable=False)
    ssl_mode: Mapped[str] = mapped_column(String(32), default="prefer", nullable=False)

    monitoring_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    poll_interval_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    pg_version: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    last_connected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    workspace = relationship("Workspace", back_populates="connections")
    snapshots = relationship("MonitoringSnapshot", back_populates="connection", cascade="all, delete-orphan")
    query_stats = relationship("QueryStatistic", back_populates="connection", cascade="all, delete-orphan")
    analyses = relationship("QueryAnalysis", back_populates="connection", cascade="all, delete-orphan")
    index_snapshots = relationship("IndexAnalysis", back_populates="connection", cascade="all, delete-orphan")
    alert_events = relationship("AlertEvent", back_populates="connection", cascade="all, delete-orphan")
