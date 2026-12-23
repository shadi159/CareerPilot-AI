
"""Ground truth contracts for PDF extraction evaluation."""

from collections.abc import Iterable
from enum import StrEnum
from typing import Annotated, Literal, Self
from app.core.enums import AnalysisErrorCode
from app.core.constants import (
    MAX_EXTRACTED_TEXT_LENGTH,
    MAX_PDF_PAGES,
    PDF_PAGE_SEPARATOR,
)
from .metadata_schema import DocumentId
import unicodedata

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    StringConstraints,
    field_validator,
    model_validator,
)

GROUND_TRUTH_SCHEMA_VERSION = "2.0.0"


class PageGroundTruth(BaseModel):
    """Expected text content of an individual PDF page."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
    )

    page_number: StrictInt = Field(
        ge=1,
    )

    expected_text: StrictStr

    @property
    def character_count(self) -> int:
        """Return the number of Unicode code points."""

        return len(self.expected_text)

    @property
    def word_count(self) -> int:
        """Return the whitespace-delimited word count."""

        return len(self.expected_text.split())

    @property
    def has_text(self) -> bool:
        """Return whether the page contains non-whitespace text."""

        return bool(self.expected_text.strip())

    @property
    def is_empty(self) -> bool:
        """Return whether the page has no meaningful text."""

        return not self.has_text



class ReadingBlockType(StrEnum):
    """Semantic types of reading order blocks."""

    HEADER = "header"
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    TABLE_CELL = "table_cell"
    SIDEBAR = "sidebar"
    FOOTER = "footer"
    CAPTION = "caption"
    OTHER = "other"


BlockId = Annotated[
    str,
    StringConstraints(
        strict=True,
        pattern=r"^block_[0-9]{4}$",
    ),
]


class ReadingOrderBlock(BaseModel):
    """Expected logical text block within a PDF page."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
    )

    block_id: BlockId

    page_number: StrictInt = Field(ge=1)

    block_type: ReadingBlockType

    expected_text: StrictStr

    start_offset: StrictInt = Field(ge=0)

    end_offset: StrictInt = Field(ge=1)

    @field_validator("expected_text")
    @classmethod
    def validate_expected_text(cls, value: str) -> str:
        """Reject empty or whitespace-only blocks."""

        if not value.strip():
            raise ValueError(
                "Reading order blocks must contain text."
            )

        return value

    @model_validator(mode="after")
    def validate_offsets(self) -> Self:
        """Verify the internal consistency of block offsets."""

        if self.end_offset <= self.start_offset:
            raise ValueError(
                "End offset must be greater than start offset."
            )

        if (
            self.end_offset - self.start_offset
            != len(self.expected_text)
        ):
            raise ValueError(
                "Block offset length must match expected text length."
            )

        return self

    @property
    def character_count(self) -> int:
        """Return the number of Unicode code points."""

        return len(self.expected_text)


class ReadingOrderSequence(BaseModel):
    """An acceptable sequence of reading order blocks."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
    )

    block_ids: tuple[BlockId, ...] = Field(
        min_length=1,
    )

    @field_validator("block_ids")
    @classmethod
    def validate_unique_blocks(
        cls,
        values: tuple[str, ...],
    ) -> tuple[str, ...]:
        """Reject repeated block identifiers."""

        if len(values) != len(set(values)):
            raise ValueError(
                "Reading order block IDs must be unique."
            )

        return values

    @property
    def block_count(self) -> int:
        """Return the number of blocks in the sequence."""

        return len(self.block_ids)


class PhraseCategory(StrEnum):
    """Categories of important document phrases."""

    SKILL = "skill"
    JOB_TITLE = "job_title"
    PERSON_NAME = "person_name"
    ORGANIZATION = "organization"
    EDUCATION = "education"
    CERTIFICATION = "certification"
    EMAIL = "email"
    PHONE = "phone"
    URL = "url"
    DATE = "date"
    NUMERIC = "numeric"
    OTHER = "other"


class PhraseMatchingMode(StrEnum):
    """Supported phrase matching strategies."""

    EXACT = "exact"
    CASE_INSENSITIVE = "case_insensitive"
    NORMALIZED = "normalized"

class PhraseMatchingScope(StrEnum):
    """Define the boundary policy for phrase matching."""

    SUBSTRING = "substring"
    WHOLE_PHRASE = "whole_phrase"

class RequiredPhrase(BaseModel):
    """A phrase that must be preserved during extraction."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
    )

    text: StrictStr

    category: PhraseCategory

    page_number: StrictInt | None = Field(
        default=None,
        ge=1,
    )

    matching_mode: PhraseMatchingMode = (
        PhraseMatchingMode.EXACT
    )

    matching_scope: PhraseMatchingScope = (
        PhraseMatchingScope.WHOLE_PHRASE
    )

    min_occurrences: StrictInt = Field(
        default=1,
        ge=1,
    )

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        """Reject empty or whitespace-only phrases."""

        if not value.strip():
            raise ValueError(
                "Required phrases must contain text."
            )

        return value

    @property
    def character_count(self) -> int:
        """Return the number of Unicode code points."""

        return len(self.text)

    @property
    def is_page_specific(self) -> bool:
        """Return whether matching is restricted to a page."""

        return self.page_number is not None


class ExpectedExtractionStatus(StrEnum):
    """Expected outcome of PDF text extraction."""

    SUCCESS = "success"
    SUCCESS_WITH_WARNINGS = "success_with_warnings"
    FAILURE = "failure"


class ExtractionWarningCode(StrEnum):
    """Warning codes used by extraction evaluation."""

    EMPTY_PAGE = "empty_page"
    LOW_TEXT_DENSITY = "low_text_density"
    REPLACEMENT_CHARACTERS = "replacement_characters"
    SUSPECTED_MISSING_TEXT = "suspected_missing_text"
    AMBIGUOUS_READING_ORDER = "ambiguous_reading_order"
    COMPLEX_LAYOUT = "complex_layout"
    BIDI_ANOMALY = "bidi_anomaly"
    ROTATED_TEXT = "rotated_text"
    OVERLAPPING_TEXT = "overlapping_text"
    UNSUPPORTED_SCRIPT = "unsupported_script"
    SUSPECTED_ENCODING_ISSUE = "suspected_encoding_issue"
    LOW_EXTRACTION_QUALITY = "low_extraction_quality"


EXTRACTION_ERROR_CODES = frozenset({
    AnalysisErrorCode.NO_EXTRACTABLE_TEXT,
    AnalysisErrorCode.TEXT_EXTRACTION_FAILED,
    AnalysisErrorCode.TEXT_LIMIT_EXCEEDED,
})


class ExpectedWarning(BaseModel):
    """An expected document-level or page-level warning."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
    )

    code: ExtractionWarningCode

    page_number: StrictInt | None = Field(
        default=None,
        ge=1,
    )

    @property
    def is_page_specific(self) -> bool:
        """Return whether the warning belongs to a page."""

        return self.page_number is not None


class ExpectedOutcome(BaseModel):
    """Expected result of an extraction attempt."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
    )

    status: ExpectedExtractionStatus

    error_code: AnalysisErrorCode | None = None

    warnings: tuple[ExpectedWarning, ...] = ()

    @field_validator("error_code")
    @classmethod
    def validate_error_code(
        cls,
        value: AnalysisErrorCode | None,
    ) -> AnalysisErrorCode | None:
        """Allow only errors relevant to PDF extraction."""

        if (
            value is not None
            and value not in EXTRACTION_ERROR_CODES
        ):
            raise ValueError(
                "Error code is not relevant to PDF extraction."
            )

        return value

    @field_validator("warnings")
    @classmethod
    def validate_unique_warnings(
        cls,
        values: tuple[ExpectedWarning, ...],
    ) -> tuple[ExpectedWarning, ...]:
        """Reject duplicate warning identities."""

        identities = {
            (warning.code, warning.page_number)
            for warning in values
        }

        if len(identities) != len(values):
            raise ValueError(
                "Expected warnings must be unique."
            )

        return values

    @model_validator(mode="after")
    def validate_outcome(self) -> Self:
        """Validate status, errors and warnings together."""

        if self.status is ExpectedExtractionStatus.FAILURE:
            if self.error_code is None:
                raise ValueError(
                    "Failed extraction requires an error code."
                )

        else:
            if self.error_code is not None:
                raise ValueError(
                    "Successful extraction cannot have an error code."
                )

            if (
                self.status is ExpectedExtractionStatus.SUCCESS
                and self.warnings
            ):
                raise ValueError(
                    "Success status cannot contain warnings."
                )

            if (
                self.status
                is ExpectedExtractionStatus.SUCCESS_WITH_WARNINGS
                and not self.warnings
            ):
                raise ValueError(
                    "Success with warnings requires warnings."
                )

        return self

    @property
    def is_successful(self) -> bool:
        """Return whether extraction is expected to succeed."""

        return self.status is not ExpectedExtractionStatus.FAILURE

    @property
    def has_warnings(self) -> bool:
        """Return whether warnings are expected."""

        return bool(self.warnings)

    @property
    def warning_count(self) -> int:
        """Return the number of expected warnings."""

        return len(self.warnings)


def prepare_phrase_matching_text(
    text: str,
    matching_mode: PhraseMatchingMode,
) -> str:
    """Prepare text for deterministic phrase matching."""

    if matching_mode == PhraseMatchingMode.EXACT:
        return text

    if matching_mode == PhraseMatchingMode.CASE_INSENSITIVE:
        return text.casefold()

    if matching_mode == PhraseMatchingMode.NORMALIZED:
        normalized = unicodedata.normalize("NFKC", text)

        normalized = normalized.casefold()

        return " ".join(normalized.split())

    raise ValueError("Unsupported phrase matching mode.")

def _is_word_character(character: str) -> bool:
    """Return whether a character belongs to a Unicode word."""

    if not character:
        return False

    category = unicodedata.category(character)

    return (
        category[0] in {"L", "N", "M"}
        or category == "Pc"
    )

def _is_token_continuation(
    text: str,
    index: int,
    direction: Literal[-1, 1],
) -> bool:
    """Check whether an adjacent character continues a token."""

    if index < 0 or index >= len(text):
        return False

    character = text[index]

    if _is_word_character(character):
        return True

    if character in {"+", "#", "@"}:
        return True

    if character == ".":
        next_index = index + direction

        if 0 <= next_index < len(text):
            return _is_word_character(
                text[next_index]
            )

    return False

def _has_valid_phrase_boundaries(
    text: str,
    start_offset: int,
    end_offset: int,
) -> bool:
    """Check the boundaries of a candidate phrase."""

    has_left_continuation = _is_token_continuation(
        text,
        start_offset - 1,
        -1,
    )

    has_right_continuation = _is_token_continuation(
        text,
        end_offset,
        1,
    )

    return not (
        has_left_continuation
        or has_right_continuation
    )

def _count_whole_phrase_occurrences(
    text: str,
    phrase: str,
) -> int:
    """Count non-overlapping, boundary-valid occurrences."""

    if not phrase:
        return 0

    count = 0
    search_offset = 0
    phrase_length = len(phrase)

    while search_offset <= len(text) - phrase_length:
        start_offset = text.find(
            phrase,
            search_offset,
        )

        if start_offset == -1:
            break

        end_offset = start_offset + phrase_length

        if _has_valid_phrase_boundaries(
            text,
            start_offset,
            end_offset,
        ):
            count += 1
            search_offset = end_offset
        else:
            search_offset = start_offset + 1

    return count


def count_phrase_occurrences(
    reference_text: str,
    phrase: RequiredPhrase,
) -> int:
    """Count non-overlapping occurrences of a required phrase."""

    prepared_text = prepare_phrase_matching_text(
        reference_text,
        phrase.matching_mode,
    )

    prepared_phrase = prepare_phrase_matching_text(
        phrase.text,
        phrase.matching_mode,
    )

    if not prepared_phrase:
        return 0

    if phrase.matching_scope == PhraseMatchingScope.SUBSTRING:
        return prepared_text.count(prepared_phrase)

    if phrase.matching_scope == PhraseMatchingScope.WHOLE_PHRASE:
        return _count_whole_phrase_occurrences(
            prepared_text,
            prepared_phrase,
        )

    raise ValueError("Unsupported phrase matching scope.")


def count_phrase_occurrences_on_pages(
    page_texts: Iterable[str],
    phrase: RequiredPhrase,
) -> int:
    """Count independently on each page before normalization.

    Page boundaries are structural, not inferred from newline sequences:
    a paragraph break inside one page is not a page break.
    """
    return sum(count_phrase_occurrences(text, phrase) for text in page_texts)


class DocumentGroundTruth(BaseModel):
    """Complete expected extraction data for a PDF document."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
    )

    document_id: DocumentId

    schema_version: Literal["2.0.0"] = GROUND_TRUTH_SCHEMA_VERSION

    expected_text: StrictStr | None

    pages: tuple[PageGroundTruth, ...] = ()

    reading_order: tuple[ReadingOrderBlock, ...] = ()

    alternative_reading_orders: tuple[
        ReadingOrderSequence, ...
    ] = ()

    required_phrases: tuple[RequiredPhrase, ...] = ()

    expected_outcome: ExpectedOutcome

    @model_validator(mode="after")
    def validate_page_numbering(self) -> Self:
        """Require unique and sequential page numbering."""

        for expected_number, page in enumerate(
            self.pages,
            start=1,
        ):
            if page.page_number != expected_number:
                raise ValueError(
                    "Pages must be ordered and numbered "
                    "consecutively starting from 1."
                )

        return self

    @model_validator(mode="after")
    def validate_document_text(self) -> Self:
        """Require consistency between page and document text."""

        if not self.pages:
            return self

        if self.expected_text is None:
            raise ValueError(
                "Document expected text must be provided "
                "when page annotations exist."
            )

        reconstructed_text = PDF_PAGE_SEPARATOR.join(
            page.expected_text
            for page in self.pages
        )

        if self.expected_text != reconstructed_text:
            raise ValueError(
                "Document expected text must exactly match "
                "the concatenated page texts."
            )

        return self

    @model_validator(mode="after")
    def validate_unique_block_ids(self) -> Self:
        """Require unique reading order block identifiers."""

        block_ids = {
            block.block_id
            for block in self.reading_order
        }

        if len(block_ids) != len(self.reading_order):
            raise ValueError(
                "Reading order block IDs must be unique."
            )

        return self

    @model_validator(mode="after")
    def validate_block_references(self) -> Self:
        """Validate page references and block text offsets."""

        pages_by_number = {
            page.page_number: page
            for page in self.pages
        }

        for block in self.reading_order:

            page = pages_by_number.get(
                block.page_number
            )

            if page is None:
                raise ValueError(
                    "Reading order block references "
                    "an unknown page."
                )

            if not (
                0 <= block.start_offset
                < block.end_offset
                <= len(page.expected_text)
            ):
                raise ValueError(
                    "Reading order block offsets "
                    "exceed valid page boundaries."
                )

            actual_text = page.expected_text[
                block.start_offset:block.end_offset
            ]

            if actual_text != block.expected_text:
                raise ValueError(
                    "Reading order block text must "
                    "exactly match its page text span."
                )

        return self

    @model_validator(mode="after")
    def validate_non_overlapping_blocks(self) -> Self:
        """Reject overlapping text spans on the same page."""

        blocks_by_page: dict[
            int, list[ReadingOrderBlock]
        ] = {}

        for block in self.reading_order:
            blocks_by_page.setdefault(
                block.page_number,
                [],
            ).append(block)

        for blocks in blocks_by_page.values():

            sorted_blocks = sorted(
                blocks,
                key=lambda block: block.start_offset,
            )

            for previous, current in zip(
                sorted_blocks,
                sorted_blocks[1:],
            ):
                if current.start_offset < previous.end_offset:
                    raise ValueError(
                        "Reading order blocks must not "
                        "overlap on the same page."
                    )

        return self

    @model_validator(mode="after")
    def validate_alternative_reading_orders(self) -> Self:
        """Require distinct permutations of primary blocks."""

        primary_order = tuple(
            block.block_id
            for block in self.reading_order
        )

        primary_ids = set(primary_order)

        seen_orders = {primary_order}

        for alternative in self.alternative_reading_orders:

            alternative_ids = alternative.block_ids

            if (
                len(alternative_ids) != len(primary_order)
                or set(alternative_ids) != primary_ids
            ):
                raise ValueError(
                    "Alternative reading orders must "
                    "contain exactly the primary block IDs."
                )

            if alternative_ids in seen_orders:
                raise ValueError(
                    "Alternative reading orders must be "
                    "distinct from the primary order "
                    "and from each other."
                )

            seen_orders.add(alternative_ids)

        return self

    @model_validator(mode="after")
    def validate_unique_required_phrases(self) -> Self:
        """Reject duplicate required phrase definitions."""

        seen_phrases = set()

        for phrase in self.required_phrases:

            prepared_phrase = prepare_phrase_matching_text(
                phrase.text,
                phrase.matching_mode,
            )

            phrase_key = (
                prepared_phrase,
                phrase.category,
                phrase.page_number,
                phrase.matching_mode,
                phrase.matching_scope
            )

            if phrase_key in seen_phrases:
                raise ValueError(
                    "Required phrase definitions must be unique."
                )

            seen_phrases.add(phrase_key)

        return self

    @model_validator(mode="after")
    def validate_required_phrases(self) -> Self:
        """Validate required phrases against reference text."""

        pages_by_number = {
            page.page_number: page
            for page in self.pages
        }

        for phrase in self.required_phrases:

            if phrase.page_number is None:

                if self.expected_text is None:
                    raise ValueError(
                        "Required phrases need known "
                        "document reference text."
                    )

                if self.pages:
                    occurrences = count_phrase_occurrences_on_pages(
                        (page.expected_text for page in self.pages),
                        phrase,
                    )
                else:
                    # Without annotations the actual page boundaries are
                    # unknown. Keep paragraph breaks meaningful.
                    occurrences = count_phrase_occurrences(
                        self.expected_text, phrase
                    )

            else:

                page = pages_by_number.get(
                    phrase.page_number
                )

                if page is None:
                    raise ValueError(
                        "Required phrase references "
                        "an unknown page."
                    )

                occurrences = count_phrase_occurrences(
                    page.expected_text, phrase
                )

            if occurrences < phrase.min_occurrences:
                raise ValueError(
                    "Required phrase does not meet "
                    "the minimum occurrence count "
                    "in the reference text."
                )

        return self

    @model_validator(mode="after")
    def validate_successful_outcome(self) -> Self:
        """Validate reference data for successful extraction."""

        if not self.expected_outcome.is_successful:
            return self

        if self.expected_text is None:
            raise ValueError(
                "Successful extraction requires "
                "known reference text."
            )

        if not self.expected_text.strip():
            raise ValueError(
                "Successful extraction requires "
                "non-empty reference text."
            )

        if self.page_count > MAX_PDF_PAGES:
            raise ValueError(
                "Successful extraction cannot exceed "
                "the supported page limit."
            )

        if len(self.expected_text) > MAX_EXTRACTED_TEXT_LENGTH:
            raise ValueError(
                "Successful extraction cannot exceed "
                "the supported text length limit."
            )

        return self

    @property
    def page_count(self) -> int:
        """Return the number of annotated pages."""

        return len(self.pages)

    @property
    def character_count(self) -> int | None:
        """Return the expected number of Unicode code points."""

        if self.expected_text is None:
            return None

        return len(self.expected_text)

    @property
    def word_count(self) -> int | None:
        """Return the expected whitespace-separated word count."""

        if self.expected_text is None:
            return None

        return len(self.expected_text.split())

    @property
    def has_text(self) -> bool:
        """Return whether reference text contains content."""

        return bool(
            self.expected_text is not None
            and self.expected_text.strip()
        )

    @property
    def has_known_text(self) -> bool:
        """Return whether reference text is available."""

        return self.expected_text is not None

    @property
    def block_count(self) -> int:
        """Return the number of reading order blocks."""

        return len(self.reading_order)

    @property
    def required_phrase_count(self) -> int:
        """Return the number of required phrases."""

        return len(self.required_phrases)

    @property
    def alternative_order_count(self) -> int:
        """Return the number of alternative reading orders."""

        return len(self.alternative_reading_orders)

    @property
    def empty_page_numbers(self) -> tuple[int, ...]:
        """Return annotated page numbers without text."""

        return tuple(
            page.page_number
            for page in self.pages
            if page.is_empty
        )

    @property
    def is_expected_to_succeed(self) -> bool:
        """Return whether extraction should succeed."""

        return self.expected_outcome.is_successful

    def get_page(
        self,
        page_number: int,
    ) -> PageGroundTruth | None:
        """Return the annotated page with the given number."""

        for page in self.pages:
            if page.page_number == page_number:
                return page

        return None

    def get_block(
        self,
        block_id: str,
    ) -> ReadingOrderBlock | None:
        """Return the reading order block with the given ID."""

        for block in self.reading_order:
            if block.block_id == block_id:
                return block

        return None