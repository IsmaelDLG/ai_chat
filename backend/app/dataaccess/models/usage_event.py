from datetime import datetime, timezone as tz

from sqlalchemy import DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.dataaccess.db import Base


class UsageEvent(Base):
    """Un uso de un recurso limitado (respuesta del LLM, título o búsqueda web)."""

    __tablename__ = "usage_events"
    __table_args__ = (Index("ix_usage_events_kind_created_at", "kind", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(tz.utc)
    )
