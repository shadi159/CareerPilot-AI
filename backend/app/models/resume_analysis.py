
"""SQLAlchemy model for AI-powered resume analysis."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import (
    ANALYSIS_PIPELINE_VERSION,
    ANALYSIS_SCHEMA_VERSION,
    MAX_ANALYSIS_RESULT_SIZE,
    MAX_ERROR_MESSAGE_LENGTH,
    MAX_EXTRACTED_TEXT_LENGTH,
)
from app.core.database import Base
from app.core.enums import AnalysisStatus, DetectedLanguage


class ResumeAnalysis(Base):
    """Stores an AI analysis of an uploaded resume."""

    __tablename__ = "resume_analyses"


    __table_args__ = (
        # Supported analysis statuses
        CheckConstraint(
            "status IN ("
            f"'{AnalysisStatus.PENDING.value}', "
            f"'{AnalysisStatus.PROCESSING.value}', "
            f"'{AnalysisStatus.COMPLETED.value}', "
            f"'{AnalysisStatus.FAILED.value}'"
            ")",
            name="ck_resume_analyses_status",
        ),

        # Supported language classifications
        CheckConstraint(
            "detected_language IS NULL OR "
            "detected_language IN ("
            f"'{DetectedLanguage.ENGLISH.value}', "
            f"'{DetectedLanguage.HEBREW.value}', "
            f"'{DetectedLanguage.MIXED.value}', "
            f"'{DetectedLanguage.UNKNOWN.value}'"
            ")",
            name="ck_resume_analyses_language",
        ),

        # Non-negative processing duration
        CheckConstraint(
            "processing_time_ms IS NULL OR "
            "processing_time_ms >= 0",
            name="ck_resume_analyses_processing_time",
        ),

        # Extracted text length
        CheckConstraint(
            "extracted_text IS NULL OR "
            "(char_length(extracted_text) > 0 AND "
            f"char_length(extracted_text) <= "
            f"{MAX_EXTRACTED_TEXT_LENGTH})",
            name="ck_resume_analyses_text_length",
        ),

        # JSON result must be an object
        CheckConstraint(
            "analysis_result IS NULL OR "
            "jsonb_typeof(analysis_result) = 'object'",
            name="ck_resume_analyses_result_type",
        ),

        # Maximum JSON result size in bytes
        CheckConstraint(
            "analysis_result IS NULL OR "
            "octet_length(analysis_result::text) <= "
            f"{MAX_ANALYSIS_RESULT_SIZE}",
            name="ck_resume_analyses_result_size",
        ),

        # Safe error message length
        CheckConstraint(
            "error_message IS NULL OR "
            "(char_length(btrim(error_message)) > 0 AND "
            f"char_length(error_message) <= "
            f"{MAX_ERROR_MESSAGE_LENGTH})",
            name="ck_resume_analyses_error_length",
        ),

        # Timestamp consistency
        CheckConstraint(
            """
            updated_at >= created_at
            AND (
                started_at IS NULL
                OR started_at >= created_at
            )
            AND (
                completed_at IS NULL
                OR completed_at >= created_at
            )
            AND (
                started_at IS NULL
                OR completed_at IS NULL
                OR completed_at >= started_at
            )
            """,
            name="ck_resume_analyses_timestamps",
        ),

        # Analysis lifecycle consistency
        CheckConstraint(
            """
            (
                status = 'pending'
                AND extracted_text IS NULL
                AND detected_language IS NULL
                AND analysis_result IS NULL
                AND started_at IS NULL
                AND completed_at IS NULL
                AND processing_time_ms IS NULL
                AND error_code IS NULL
                AND error_message IS NULL
            )
            OR
            (
                status = 'processing'
                AND extracted_text IS NULL
                AND detected_language IS NULL
                AND analysis_result IS NULL
                AND started_at IS NOT NULL
                AND completed_at IS NULL
                AND processing_time_ms IS NULL
                AND error_code IS NULL
                AND error_message IS NULL
            )
            OR
            (
                status = 'completed'
                AND extracted_text IS NOT NULL
                AND detected_language IS NOT NULL
                AND analysis_result IS NOT NULL
                AND started_at IS NOT NULL
                AND completed_at IS NOT NULL
                AND processing_time_ms IS NOT NULL
                AND error_code IS NULL
                AND error_message IS NULL
            )
            OR
            (
                status = 'failed'
                AND extracted_text IS NULL
                AND detected_language IS NULL
                AND analysis_result IS NULL
                AND completed_at IS NOT NULL
                AND error_code IS NOT NULL
                AND char_length(btrim(error_code)) > 0
                AND error_message IS NOT NULL
                AND (
                    (
                        started_at IS NULL
                        AND processing_time_ms IS NULL
                    )
                    OR
                    (
                        started_at IS NOT NULL
                        AND processing_time_ms IS NOT NULL
                    )
                )
            )
            """,
            name="ck_resume_analyses_state",
        ),

        # Analysis history index
        Index(
            "ix_resume_analyses_history",
            "resume_id",
            text("created_at DESC"),
            text("id DESC"),
        ),

        # Only one active analysis per resume
        Index(
            "uq_resume_analyses_active",
            "resume_id",
            unique=True,
            postgresql_where=text(
                "status IN ('pending', 'processing')"
            ),
        ),

        # Pending analysis recovery index
        Index(
            "ix_resume_analyses_pending",
            "created_at",
            postgresql_where=text("status = 'pending'"),
        ),

        # Processing timeout recovery index
        Index(
            "ix_resume_analyses_processing",
            "started_at",
            postgresql_where=text("status = 'processing'"),
        ),
    )

    # Primary key
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    # Foreign key
    resume_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("resumes.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Analysis lifecycle
    status: Mapped[str] = mapped_column(
        String(20),
        default=AnalysisStatus.PENDING.value,
        server_default=AnalysisStatus.PENDING.value,
        nullable=False,
    )

    # Extracted resume content
    extracted_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        deferred=True,
    )

    detected_language: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    # Structured AI analysis result
    analysis_result: Mapped[dict | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
        deferred=True,
    )

    # Schema and pipeline versioning
    schema_version: Mapped[str] = mapped_column(
        String(20),
        default=ANALYSIS_SCHEMA_VERSION,
        server_default=ANALYSIS_SCHEMA_VERSION,
        nullable=False,
    )

    pipeline_version: Mapped[str] = mapped_column(
        String(30),
        default=ANALYSIS_PIPELINE_VERSION,
        server_default=ANALYSIS_PIPELINE_VERSION,
        nullable=False,
    )

    # AI model metadata
    model_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    model_revision: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    # Performance metadata
    processing_time_ms: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    # Safe error information
    error_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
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

    # Analysis lifecycle timestamps
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
