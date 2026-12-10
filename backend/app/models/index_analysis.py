import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import UUIDPrimaryKeyMixin, utcnow


class IndexAnalysis(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "index_analysis"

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
    schema_name: Mapped[str] = mapped_column(String(128), nullable=False)
    table_name: Mapped[str] = mapped_column(String(128), nullable=False)
    index_name: Mapped[str] = mapped_column(String(128), nullable=False)
    index_type: Mapped[str] = mapped_column(String(64), nullable=False)
    index_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    idx_scan: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    idx_tup_read: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    idx_tup_fetch: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    is_unique: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    table_seq_scan: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    table_idx_scan: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    table_live_tuples: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    recommendation_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    connection = relationship("DatabaseConnection", back_populates="index_snapshots")
