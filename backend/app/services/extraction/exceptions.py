
from app.core.enums import AnalysisErrorCode


class ExtractionError(Exception):
    """Base exception for document extraction failures."""

    def __init__(
        self,
        code: AnalysisErrorCode,
        message: str,
    ) -> None:
        self.code = code
        self.message = message

        super().__init__(message)


class InvalidDocumentError(ExtractionError):
    """Raised when a document is invalid or unreadable."""

    def __init__(
        self,
        message: str = "The document is invalid or unreadable.",
    ) -> None:
        super().__init__(
            code=AnalysisErrorCode.TEXT_EXTRACTION_FAILED,
            message=message,
        )


class EncryptedDocumentError(ExtractionError):
    """Raised when a document requires a password."""

    def __init__(self) -> None:
        super().__init__(
            code=AnalysisErrorCode.TEXT_EXTRACTION_FAILED,
            message="Encrypted documents are not supported.",
        )


class NoExtractableTextError(ExtractionError):
    """Raised when a document contains no extractable text."""

    def __init__(self) -> None:
        super().__init__(
            code=AnalysisErrorCode.NO_EXTRACTABLE_TEXT,
            message="The document contains no extractable text.",
        )


class ExtractionLimitExceededError(ExtractionError):
    """Raised when an extraction resource limit is exceeded."""

    def __init__(
        self,
        message: str = "A document extraction limit was exceeded.",
    ) -> None:
        super().__init__(
            code=AnalysisErrorCode.TEXT_LIMIT_EXCEEDED,
            message=message,
        )
