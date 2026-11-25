import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import JSON, BigInteger, DateTime, Float, ForeignKey, Integer, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import UUIDPrimaryKeyMixin, utcnow


class MonitoringSnapshot(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "monitoring_snapshots"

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

    db_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    total_connections: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active_connections: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    idle_connections: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    waiting_connections: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_connections: Mapped[int] = mapped_column(Integer, default=100, nullable=False)

    cache_hit_ratio: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    transactions_committed: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    transactions_rolled_back: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    tps: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    deadlocks: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    tup_returned: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    tup_fetched: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    tup_inserted: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    tup_updated: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    tup_deleted: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    seq_scans: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    idx_scans: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    health_score: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    connection = relationship("DatabaseConnection", back_populates="snapshots")
