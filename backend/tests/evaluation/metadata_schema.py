
"""Metadata contracts for the PDF extraction evaluation dataset."""

from enum import StrEnum
import unicodedata

from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StringConstraints,
    field_validator,
    model_validator,
)

class DatasetSplit(StrEnum):
    """Dataset partition used for development and evaluation."""

    DEVELOPMENT = "development"
    VALIDATION = "validation"
    HELD_OUT = "held_out"


class DatasetCategory(StrEnum):
    """Primary evaluation categories."""

    LANGUAGE = "language"
    FONTS = "fonts"
    PRODUCERS = "producers"
    LAYOUT = "layout"
    EDGE_CASES = "edge_cases"
    REALISTIC_CVS = "realistic_cvs"


class DocumentLanguage(StrEnum):
    """Expected language classification of a document."""

    ENGLISH = "en"
    HEBREW = "he"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class TextDirection(StrEnum):
    """Expected directionality classification."""

    LTR = "ltr"
    RTL = "rtl"
    MIXED = "mixed"
    NEUTRAL = "neutral"


class DocumentLayout(StrEnum):
    """Supported document layout evaluation scenarios."""

    SINGLE_COLUMN = "single_column"
    TWO_COLUMNS = "two_columns"
    THREE_COLUMNS = "three_columns"

    LEFT_SIDEBAR = "left_sidebar"
    RIGHT_SIDEBAR = "right_sidebar"

    TABLE_BASED = "table_based"
    HYBRID = "hybrid"

    HEADER_FOOTER = "header_footer"
    MULTI_PAGE = "multi_page"

    ROTATED_TEXT = "rotated_text"
    TEXT_IMAGE_OVERLAP = "text_image_overlap"

    GRID_BASED = "grid_based"
    FREE_FORM = "free_form"

    UNKNOWN = "unknown"
    OTHER = "other"




DATASET_METADATA_SCHEMA_VERSION = "1.0.0"

MAX_FONT_FAMILIES = 50
MAX_FONT_STYLES = 50


DocumentId = Annotated[
    str,
    StringConstraints(
        strict=True,
        pattern=r"^pdf_[0-9]{4}$",
    ),
]


SourceGroupId = Annotated[
    str,
    StringConstraints(
        strict=True,
        min_length=1,
        max_length=100,
        pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$",
    ),
]


MetadataName = Annotated[
    str,
    StringConstraints(
        strict=True,
        strip_whitespace=True,
        min_length=1,
        max_length=150,
    ),
]


class DatasetMetadata(BaseModel):
    """Validated metadata for a PDF evaluation document."""

    model_config = ConfigDict(
    extra="forbid",
    frozen=True,
    validate_default=True,
    )

    document_id: DocumentId

    schema_version: Literal["1.0.0"] = (
        DATASET_METADATA_SCHEMA_VERSION
    )

    source_group_id: SourceGroupId

    synthetic: StrictBool

    split: DatasetSplit

    categories: tuple[DatasetCategory, ...] = Field(
        min_length=1,
        max_length=len(DatasetCategory),
    )

    font_families: tuple[MetadataName, ...] = Field(
        max_length=MAX_FONT_FAMILIES,
    )

    font_styles: tuple[MetadataName, ...] = Field(
        max_length=MAX_FONT_STYLES,
    )   

    producer: MetadataName

    language: DocumentLanguage

    base_direction: TextDirection

    layout: DocumentLayout

    page_count: StrictInt | None = Field(
        ge=1,
        description=(
            "Known document page count, or null when "
            "the page count cannot be determined."
        ),
    )

    redistribution_approved: StrictBool = False


    @field_validator("categories")
    @classmethod
    def validate_unique_categories(
        cls,
        values: tuple[DatasetCategory, ...],
    ) -> tuple[DatasetCategory, ...]:
        """Reject duplicate evaluation categories."""

        if len(values) != len(set(values)):
            raise ValueError(
                "Dataset categories must be unique."
            )

        return values

    @staticmethod
    def _validate_metadata_name(value: str) -> str:
        """Reject control characters in metadata names."""

        if any(
            unicodedata.category(character) == "Cc"
            for character in value
        ):
            raise ValueError(
                "Metadata names must not contain control characters."
            )

        return value

    @field_validator("producer")
    @classmethod
    def validate_producer(cls, value: str) -> str:
        """Validate the document producer name."""

        return cls._validate_metadata_name(value)

    @field_validator("font_families", "font_styles")
    @classmethod
    def validate_font_names(
        cls,
        values: tuple[str, ...],
    ) -> tuple[str, ...]:
        """Validate font names and reject duplicate entries."""

        normalized_values: set[str] = set()

        for value in values:
            cls._validate_metadata_name(value)

            normalized = unicodedata.normalize(
                "NFC",
                value,
            ).casefold()

            if normalized in normalized_values:
                raise ValueError(
                    "Font metadata entries must be unique."
                )

            normalized_values.add(normalized)

        return values

    @model_validator(mode="after")
    def validate_redistribution_policy(self) -> Self:
        """Prevent approval of non-synthetic documents."""

        if self.redistribution_approved and not self.synthetic:
            raise ValueError(
                "Only synthetic documents may be approved "
                "for redistribution."
            )

        return self

    @property
    def has_known_page_count(self) -> bool:
        """Return whether the document page count is known."""

        return self.page_count is not None

    @property
    def is_page_count_unknown(self) -> bool:
        """Return whether the document page count is unknown."""

        return self.page_count is None