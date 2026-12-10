
"""Shared enumerations for resume analysis and asynchronous processing."""

from enum import StrEnum


class AnalysisStatus(StrEnum):
    """Lifecycle states of a resume analysis."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class DetectedLanguage(StrEnum):
    """Supported resume language classifications."""

    ENGLISH = "en"
    HEBREW = "he"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class ProfileReviewStatus(StrEnum):
    """Human-in-the-loop profile review states."""

    DRAFT = "draft"
    REVIEWED = "reviewed"
    MODIFIED = "modified"


class OutboxStatus(StrEnum):
    """Transactional outbox delivery states."""

    PENDING = "pending"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"


class OutboxEventType(StrEnum):
    """Supported asynchronous event types."""

    RESUME_ANALYSIS_REQUESTED = "resume.analysis.requested"


class AggregateType(StrEnum):
    """Entity types associated with outbox events."""

    RESUME_ANALYSIS = "resume_analysis"


class AnalysisErrorCode(StrEnum):
    """Safe error codes for resume analysis failures."""

    NO_EXTRACTABLE_TEXT = "NO_EXTRACTABLE_TEXT"
    UNSUPPORTED_LANGUAGE = "UNSUPPORTED_LANGUAGE"
    TEXT_EXTRACTION_FAILED = "TEXT_EXTRACTION_FAILED"
    TEXT_LIMIT_EXCEEDED = "TEXT_LIMIT_EXCEEDED"
    MODEL_LOADING_FAILED = "MODEL_LOADING_FAILED"
    MODEL_INFERENCE_FAILED = "MODEL_INFERENCE_FAILED"
    ANALYSIS_TIMEOUT = "ANALYSIS_TIMEOUT"
    QUEUE_TIMEOUT = "QUEUE_TIMEOUT"
    TASK_DISPATCH_FAILED = "TASK_DISPATCH_FAILED"
    USER_INACTIVE = "USER_INACTIVE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class SkillSource(StrEnum):
    """Origin of a skill in an analysis or edited profile."""

    EXPLICIT = "explicit"
    INFERRED = "inferred"
    USER_PROVIDED = "user_provided"
    USER_CORRECTED = "user_corrected"


class ExtractionMethod(StrEnum):
    """Methods used to extract information from resumes."""

    RULE_BASED = "rule_based"
    DEEP_LEARNING = "deep_learning"
    HYBRID = "hybrid"


class SkillReviewStatus(StrEnum):
    """User review states for individual skills."""

    UNREVIEWED = "unreviewed"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
