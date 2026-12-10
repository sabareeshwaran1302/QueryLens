import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import UUIDPrimaryKeyMixin, utcnow


class QueryAnalysis(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "query_analysis"

    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("database_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    sql_text: Mapped[str] = mapped_column(Text, nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(32), default="explain", nullable=False)

    estimated_startup_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_total_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_rows: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    actual_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    actual_rows: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    plan_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    findings_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    recommendations_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        index=True,
        nullable=False,
    )

    connection = relationship("DatabaseConnection", back_populates="analyses")
