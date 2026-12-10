
"""SQLAlchemy model for transactional outbox events."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import (
    MAX_ERROR_MESSAGE_LENGTH,
    OUTBOX_MAX_ATTEMPTS,
    OUTBOX_MAX_PAYLOAD_SIZE,
)
from app.core.database import Base
from app.core.enums import (
    AggregateType,
    OutboxEventType,
    OutboxStatus,
)


class OutboxEvent(Base):
    """Stores events awaiting reliable asynchronous publication."""

    __tablename__ = "outbox_events"


    __table_args__ = (
        # Supported outbox statuses
        CheckConstraint(
            "status IN ("
            f"'{OutboxStatus.PENDING.value}', "
            f"'{OutboxStatus.PUBLISHING.value}', "
            f"'{OutboxStatus.PUBLISHED.value}', "
            f"'{OutboxStatus.FAILED.value}'"
            ")",
            name="ck_outbox_events_status",
        ),

        # Non-negative attempt counter
        CheckConstraint(
            "attempts >= 0",
            name="ck_outbox_events_attempts",
        ),

        # Supported retry limit
        CheckConstraint(
            f"max_attempts BETWEEN 1 AND {OUTBOX_MAX_ATTEMPTS}",
            name="ck_outbox_events_max_attempts",
        ),

        # Attempts cannot exceed the configured limit
        CheckConstraint(
            "attempts <= max_attempts",
            name="ck_outbox_events_attempt_limit",
        ),

        # Payload must be a JSON object
        CheckConstraint(
            "jsonb_typeof(payload) = 'object'",
            name="ck_outbox_events_payload_type",
        ),

        # Maximum payload size in bytes
        CheckConstraint(
            "octet_length(payload::text) <= "
            f"{OUTBOX_MAX_PAYLOAD_SIZE}",
            name="ck_outbox_events_payload_size",
        ),

        # Non-empty event identification
        CheckConstraint(
            """
            char_length(btrim(event_type)) > 0
            AND char_length(btrim(aggregate_type)) > 0
            """,
            name="ck_outbox_events_identification",
        ),

        # Safe error message length
        CheckConstraint(
            "last_error IS NULL OR "
            "(char_length(btrim(last_error)) > 0 AND "
            f"char_length(last_error) <= "
            f"{MAX_ERROR_MESSAGE_LENGTH})",
            name="ck_outbox_events_error_length",
        ),

        # Timestamp consistency
        CheckConstraint(
            """
            updated_at >= created_at
            AND next_attempt_at >= created_at
            AND (
                locked_at IS NULL
                OR (
                    locked_at >= created_at
                    AND locked_at <= updated_at
                )
            )
            AND (
                published_at IS NULL
                OR (
                    published_at >= created_at
                    AND published_at <= updated_at
                )
            )
            """,
            name="ck_outbox_events_timestamps",
        ),

        # Outbox lifecycle consistency
        CheckConstraint(
            """
            (
                status = 'pending'
                AND locked_at IS NULL
                AND locked_by IS NULL
                AND published_at IS NULL
                AND attempts < max_attempts
            )
            OR
            (
                status = 'publishing'
                AND locked_at IS NOT NULL
                AND locked_by IS NOT NULL
                AND char_length(btrim(locked_by)) > 0
                AND published_at IS NULL
                AND attempts >= 1
            )
            OR
            (
                status = 'published'
                AND locked_at IS NULL
                AND locked_by IS NULL
                AND published_at IS NOT NULL
                AND last_error IS NULL
                AND attempts >= 1
            )
            OR
            (
                status = 'failed'
                AND locked_at IS NULL
                AND locked_by IS NULL
                AND published_at IS NULL
                AND last_error IS NOT NULL
            )
            """,
            name="ck_outbox_events_state",
        ),

        # Resume analysis events contain only the analysis UUID
        CheckConstraint(
            f"""
            event_type <> '{OutboxEventType.RESUME_ANALYSIS_REQUESTED.value}'
            OR (
                aggregate_type = '{AggregateType.RESUME_ANALYSIS.value}'
                AND payload = jsonb_build_object(
                    'analysis_id',
                    aggregate_id::text
                )
            )
            """,
            name="ck_outbox_events_analysis_payload",
        ),

        # Events ready for publication
        Index(
            "ix_outbox_events_pending",
            "next_attempt_at",
            "created_at",
            "id",
            postgresql_where=text("status = 'pending'"),
        ),

        # Stale dispatcher claim recovery
        Index(
            "ix_outbox_events_publishing",
            "locked_at",
            postgresql_where=text("status = 'publishing'"),
        ),

        # Aggregate event lookup and cleanup
        Index(
            "ix_outbox_events_aggregate",
            "aggregate_type",
            "aggregate_id",
        ),

        # One request event per resume analysis
        Index(
            "uq_outbox_events_resume_analysis",
            "aggregate_id",
            "event_type",
            unique=True,
            postgresql_where=text(
                "event_type = "
                f"'{OutboxEventType.RESUME_ANALYSIS_REQUESTED.value}'"
            ),
        ),
    )

    # Primary key
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # Event identification
    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    aggregate_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    aggregate_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    # Event payload
    payload: Mapped[dict] = mapped_column(
        JSONB(none_as_null=True),
        nullable=False,
    )

    # Event lifecycle
    status: Mapped[str] = mapped_column(
        String(20),
        default=OutboxStatus.PENDING.value,
        server_default=OutboxStatus.PENDING.value,
        nullable=False,
    )

    # Retry management
    attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )

    max_attempts: Mapped[int] = mapped_column(
        Integer,
        default=OUTBOX_MAX_ATTEMPTS,
        server_default=str(OUTBOX_MAX_ATTEMPTS),
        nullable=False,
    )

    next_attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Dispatcher claim information
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    locked_by: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    # Safe publication error information
    last_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Record timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Successful publication timestamp
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
