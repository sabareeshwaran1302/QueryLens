import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import UUIDPrimaryKeyMixin, utcnow


class QueryStatistic(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "query_statistics"

    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("database_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        index=True,
        nullable=False,
    )
    query_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    calls: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    total_exec_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    mean_exec_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    min_exec_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_exec_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    stddev_exec_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rows: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    shared_blks_hit: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    shared_blks_read: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    temp_blks_written: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    stats_reset_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    connection = relationship("DatabaseConnection", back_populates="query_stats")
