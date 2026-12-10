
"""SQLAlchemy model for human-reviewed resume profiles."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import (
    INITIAL_PROFILE_REVISION,
    MAX_PROFILE_DATA_SIZE,
    PROFILE_SCHEMA_VERSION,
)
from app.core.database import Base
from app.core.enums import ProfileReviewStatus


class ResumeProfile(Base):
    """Stores the user-edited version of an AI resume analysis."""

    __tablename__ = "resume_profiles"


    __table_args__ = (
        # Only one edited profile per analysis
        UniqueConstraint(
            "analysis_id",
            name="uq_resume_profiles_analysis_id",
        ),

        # Supported profile review statuses
        CheckConstraint(
            "review_status IN ("
            f"'{ProfileReviewStatus.DRAFT.value}', "
            f"'{ProfileReviewStatus.REVIEWED.value}', "
            f"'{ProfileReviewStatus.MODIFIED.value}'"
            ")",
            name="ck_resume_profiles_review_status",
        ),

        # Valid optimistic locking revision
        CheckConstraint(
            f"revision >= {INITIAL_PROFILE_REVISION}",
            name="ck_resume_profiles_revision",
        ),

        # Profile data must be a JSON object
        CheckConstraint(
            "jsonb_typeof(profile_data) = 'object'",
            name="ck_resume_profiles_data_type",
        ),

        # Maximum profile size in bytes
        CheckConstraint(
            "octet_length(profile_data::text) <= "
            f"{MAX_PROFILE_DATA_SIZE}",
            name="ck_resume_profiles_data_size",
        ),

        # Timestamp consistency
        CheckConstraint(
            """
            updated_at >= created_at
            AND (
                reviewed_at IS NULL
                OR (
                    reviewed_at >= created_at
                    AND reviewed_at <= updated_at
                )
            )
            """,
            name="ck_resume_profiles_timestamps",
        ),

        # Profile review lifecycle consistency
        CheckConstraint(
            """
            (
                review_status = 'draft'
                AND reviewed_at IS NULL
            )
            OR
            (
                review_status IN ('reviewed', 'modified')
                AND reviewed_at IS NOT NULL
            )
            """,
            name="ck_resume_profiles_review_state",
        ),
    )

    # Primary key
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # Foreign key
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "resume_analyses.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    # User-edited professional profile
    profile_data: Mapped[dict] = mapped_column(
        JSONB(none_as_null=True),
        nullable=False,
        deferred=True,
    )

    # Profile schema version
    schema_version: Mapped[str] = mapped_column(
        String(20),
        default=PROFILE_SCHEMA_VERSION,
        server_default=PROFILE_SCHEMA_VERSION,
        nullable=False,
    )

    # Human review status
    review_status: Mapped[str] = mapped_column(
        String(20),
        default=ProfileReviewStatus.DRAFT.value,
        server_default=ProfileReviewStatus.DRAFT.value,
        nullable=False,
    )

    # Optimistic locking revision
    revision: Mapped[int] = mapped_column(
        Integer,
        default=INITIAL_PROFILE_REVISION,
        server_default=str(INITIAL_PROFILE_REVISION),
        nullable=False,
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

    # Last successful user review
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
