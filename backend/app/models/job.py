"""Public job listings with stable source identity."""
import uuid
from datetime import datetime
from sqlalchemy import Boolean, DateTime, Index, String, Text, UniqueConstraint, Uuid, func, true
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base

class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("provider", "board", "external_id", name="uq_jobs_source_id"),
        Index("ix_jobs_active_published", "active", "published_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(20))
    board: Mapped[str] = mapped_column(String(100))
    discovery_source: Mapped[str | None] = mapped_column(String(30), nullable=True)
    external_id: Mapped[str] = mapped_column(String(200))
    company: Mapped[str] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(255))
    location: Mapped[str] = mapped_column(String(500))
    workplace: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(String(2000))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
