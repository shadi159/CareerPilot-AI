"""Unit tests for PDF extraction ground truth contracts."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from app.core.constants import (
    MAX_EXTRACTED_TEXT_LENGTH,
    MAX_PDF_PAGES,
    PDF_PAGE_SEPARATOR,
)
from app.core.enums import AnalysisErrorCode

from evaluation.ground_truth_schema import (
    GROUND_TRUTH_SCHEMA_VERSION,
    EXTRACTION_ERROR_CODES,
    ExtractionWarningCode,
    DocumentGroundTruth,
    ExpectedOutcome,
    ExpectedWarning,
    PageGroundTruth,
    PhraseMatchingMode,
    PhraseMatchingScope,
    ReadingOrderBlock,
    ReadingOrderSequence,
    RequiredPhrase,
    count_phrase_occurrences,
    count_phrase_occurrences_on_pages,
    prepare_phrase_matching_text,
)


# ============================================================
# Test data factories
# ============================================================


def make_page_data(
    page_number: int = 1,
    expected_text: str = "Python Developer",
) -> dict:
    """Create page-level reference data."""

    return {
        "page_number": page_number,
        "expected_text": expected_text,
    }


def make_block_data(
    block_id: str = "block_0001",
    page_number: int = 1,
    block_type: str = "paragraph",
    expected_text: str = "Python",
    start_offset: int = 0,
) -> dict:
    """Create a reading order block with consistent offsets."""

    return {
        "block_id": block_id,
        "page_number": page_number,
        "block_type": block_type,
        "expected_text": expected_text,
        "start_offset": start_offset,
        "end_offset": start_offset + len(expected_text),
    }


def make_phrase_data(
    text: str = "Python",
    category: str = "skill",
    page_number: int | None = None,
    matching_mode: str = "exact",
    min_occurrences: int = 1,
    matching_scope: str = "whole_phrase",
) -> dict:
    """Create required phrase reference data."""

    return {
        "text": text,
        "category": category,
        "page_number": page_number,
        "matching_mode": matching_mode,
        "matching_scope": matching_scope,
        "min_occurrences": min_occurrences,
    }


def make_outcome_data(
    status: str = "success",
    error_code: str | None = None,
    warnings: list[dict] | None = None,
) -> dict:
    """Create expected extraction outcome data."""

    return {
        "status": status,
        "error_code": error_code,
        "warnings": (
            deepcopy(warnings)
            if warnings is not None
            else []
        ),
    }


def make_document_data(
    page_texts: tuple[str, ...] = ("Python Developer",),
    document_id: str = "pdf_0001",
) -> dict:
    """Create a successful reference document."""

    return {
        "document_id": document_id,
        "expected_text": PDF_PAGE_SEPARATOR.join(page_texts),
        "pages": [
            make_page_data(index, text)
            for index, text in enumerate(page_texts, 1)
        ],
        "required_phrases": [],
        "reading_order": [],
        "alternative_reading_orders": [],
        "expected_outcome": make_outcome_data(),
    }

def make_warning_data(
    code: str = "empty_page",
    page_number: int | None = None,
) -> dict:
    """Create expected extraction warning data."""

    return {
        "code": code,
        "page_number": page_number,
    }

# ============================================================
# Shared fixtures
# ============================================================


@pytest.fixture
def valid_page_data() -> dict:
    """Return fresh valid page data."""

    return make_page_data()


@pytest.fixture
def valid_block_data() -> dict:
    """Return fresh valid reading order block data."""

    return make_block_data()


@pytest.fixture
def valid_sequence_data() -> dict:
    """Return fresh valid reading order sequence data."""

    return {
        "block_ids": [
            "block_0001",
            "block_0002",
        ],
    }


@pytest.fixture
def valid_phrase_data() -> dict:
    """Return fresh valid required phrase data."""

    return make_phrase_data()


@pytest.fixture
def valid_outcome_data() -> dict:
    """Return fresh valid expected outcome data."""

    return make_outcome_data()


@pytest.fixture
def valid_document_data() -> dict:
    """Return fresh valid document reference data."""

    return make_document_data()


@pytest.fixture
def multilingual_document_data() -> dict:
    """Return a synthetic bilingual reference document."""

    return make_document_data(
        page_texts=(
            "Software Engineer\nPython, React, FastAPI",
            "מהנדס תוכנה\nהשכלה וניסיון",
        ),
    )


@pytest.fixture
def failure_document_data() -> dict:
    """Return reference data for an expected extraction failure."""

    return {
        "document_id": "pdf_0002",
        "expected_text": None,
        "pages": [],
        "required_phrases": [],
        "reading_order": [],
        "alternative_reading_orders": [],
        "expected_outcome": make_outcome_data(
            status="failure",
            error_code="TEXT_EXTRACTION_FAILED",
        ),
    }


# ============================================================
# Assertion helpers
# ============================================================


def assert_validation_error(
    exc: ValidationError,
    *,
    location: tuple | None = None,
    error_type: str | None = None,
    message: str | None = None,
) -> None:
    """Assert that a structured validation error exists."""

    assert any(
        (
            location is None
            or error["loc"] == location
        )
        and (
            error_type is None
            or error["type"] == error_type
        )
        and (
            message is None
            or message in error["msg"]
        )
        for error in exc.errors(include_url=False)
    ), (
        "Expected validation error was not found. "
        f"Location: {location!r}, "
        f"Type: {error_type!r}, "
        f"Message: {message!r}"
    )

    # ============================================================
# Test infrastructure
# ============================================================


class TestGroundTruthTestInfrastructure:
    """Verify shared test data and assertion helpers."""

    def test_valid_page_fixture(self, valid_page_data):
        page = PageGroundTruth.model_validate(
            valid_page_data
        )

        assert page.page_number == 1
        assert page.expected_text == "Python Developer"

    def test_valid_block_fixture(self, valid_block_data):
        block = ReadingOrderBlock.model_validate(
            valid_block_data
        )

        assert block.block_id == "block_0001"
        assert block.character_count == 6

    def test_valid_sequence_fixture(
        self,
        valid_sequence_data,
    ):
        sequence = ReadingOrderSequence.model_validate(
            valid_sequence_data
        )

        assert sequence.block_count == 2

    def test_valid_phrase_fixture(self, valid_phrase_data):
        phrase = RequiredPhrase.model_validate(
            valid_phrase_data
        )

        assert phrase.text == "Python"
        assert phrase.min_occurrences == 1

    def test_valid_outcome_fixture(
        self,
        valid_outcome_data,
    ):
        outcome = ExpectedOutcome.model_validate(
            valid_outcome_data
        )

        assert outcome.is_successful
        assert not outcome.has_warnings

    def test_valid_document_fixture(
        self,
        valid_document_data,
    ):
        document = DocumentGroundTruth.model_validate(
            valid_document_data
        )

        assert document.document_id == "pdf_0001"
        assert document.page_count == 1
        assert document.is_expected_to_succeed

    def test_multilingual_document_fixture(
        self,
        multilingual_document_data,
    ):
        document = DocumentGroundTruth.model_validate(
            multilingual_document_data
        )

        assert document.page_count == 2
        assert "Software Engineer" in document.expected_text
        assert "מהנדס תוכנה" in document.expected_text

    def test_failure_document_fixture(
        self,
        failure_document_data,
    ):
        document = DocumentGroundTruth.model_validate(
            failure_document_data
        )

        assert not document.is_expected_to_succeed
        assert document.expected_text is None

    def test_factory_data_is_independent(self):
        first = make_document_data()
        second = make_document_data()

        first["pages"][0]["expected_text"] = "Modified"

        assert (
            second["pages"][0]["expected_text"]
            == "Python Developer"
        )

    def test_factory_collections_are_independent(self):
        first = make_document_data()
        second = make_document_data()

        first["required_phrases"].append(
            make_phrase_data()
        )

        assert second["required_phrases"] == []

    def test_outcome_factory_copies_warnings(self):
        warnings = [{"code": "synthetic_warning"}]

        outcome = make_outcome_data(warnings=warnings)

        warnings[0]["code"] = "modified"

        assert (
            outcome["warnings"][0]["code"]
            == "synthetic_warning"
        )

    def test_validation_error_helper(self):
        with pytest.raises(ValidationError) as exc_info:
            PageGroundTruth.model_validate(
                make_page_data(page_number=0)
            )

        assert_validation_error(
            exc_info.value,
            location=("page_number",),
            error_type="greater_than_equal",
        )

    def test_validation_error_helper_rejects_mismatch(self):
        with pytest.raises(ValidationError) as exc_info:
            PageGroundTruth.model_validate(
                make_page_data(page_number=0)
            )

        with pytest.raises(AssertionError):
            assert_validation_error(
                exc_info.value,
                location=("unknown_field",),
            )

    def test_schema_version(self, valid_document_data):
        document = DocumentGroundTruth.model_validate(
            valid_document_data
        )

        assert (
            document.schema_version
            == GROUND_TRUTH_SCHEMA_VERSION
            == "2.0.0"
        )

        # ============================================================
# PageGroundTruth unit tests
# ============================================================


class TestPageGroundTruth:
    """Test page-level ground truth contracts."""

    @pytest.mark.parametrize(
        "page_number",
        [1, 2, 50, 51, 1000],
    )
    def test_valid_page_numbers(self, page_number):
        page = PageGroundTruth.model_validate(
            make_page_data(page_number=page_number)
        )

        assert page.page_number == page_number

    @pytest.mark.parametrize(
        "text",
        [
            "Software Engineer",
            "מהנדס תוכנה",
            "כישורים: Python, React, FastAPI",
            "AI \U0001F680",
            "שָׁלוֹם",
            "Cafe\u0301",
            "2023-2026",
            "C++, C#, Python",
        ],
    )
    def test_preserves_reference_text(self, text):
        page = PageGroundTruth.model_validate(
            make_page_data(expected_text=text)
        )

        assert page.expected_text == text

    @pytest.mark.parametrize(
        "text",
        [
            "",
            " ",
            "   ",
            "\t",
            "\n",
            "\r\n",
            "\u00a0\u2003",
        ],
    )
    def test_empty_page_is_allowed(self, text):
        page = PageGroundTruth.model_validate(
            make_page_data(expected_text=text)
        )

        assert page.expected_text == text
        assert not page.has_text
        assert page.is_empty

    def test_text_whitespace_is_preserved(self):
        text = "  Python\tReact\nFastAPI  "

        page = PageGroundTruth.model_validate(
            make_page_data(expected_text=text)
        )

        assert page.expected_text == text

    def test_text_beyond_extraction_limit_is_allowed(self):
        text = "A" * (MAX_EXTRACTED_TEXT_LENGTH + 1)

        page = PageGroundTruth.model_validate(
            make_page_data(expected_text=text)
        )

        assert page.character_count == (
            MAX_EXTRACTED_TEXT_LENGTH + 1
        )

    @pytest.mark.parametrize(
        "text, expected_count",
        [
            ("", 0),
            ("Python", 6),
            ("Python React", 12),
            ("שלום", 4),
            ("AI \U0001F680", 4),
            ("e\u0301", 2),
            ("\n\n", 2),
            ("  A  ", 5),
        ],
    )
    def test_character_count(self, text, expected_count):
        page = PageGroundTruth.model_validate(
            make_page_data(expected_text=text)
        )

        assert page.character_count == expected_count

    @pytest.mark.parametrize(
        "text, expected_count",
        [
            ("", 0),
            ("   ", 0),
            ("Python", 1),
            ("Python React FastAPI", 3),
            ("Python\tReact\nFastAPI", 3),
            ("מהנדס תוכנה", 2),
            ("Python   React", 2),
            ("C++", 1),
            ("AI \U0001F680", 2),
        ],
    )
    def test_word_count(self, text, expected_count):
        page = PageGroundTruth.model_validate(
            make_page_data(expected_text=text)
        )

        assert page.word_count == expected_count

    @pytest.mark.parametrize(
        "text",
        [
            "Python",
            "שלום",
            "123",
            "  Python  ",
            "\U0001F680",
            "!",
        ],
    )
    def test_non_empty_page_properties(self, text):
        page = PageGroundTruth.model_validate(
            make_page_data(expected_text=text)
        )

        assert page.has_text is True
        assert page.is_empty is False

    @pytest.mark.parametrize(
        "page_number",
        [0, -1, -100],
    )
    def test_rejects_non_positive_page_numbers(
        self,
        page_number,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PageGroundTruth.model_validate(
                make_page_data(page_number=page_number)
            )

        assert_validation_error(
            exc_info.value,
            location=("page_number",),
            error_type="greater_than_equal",
        )

    @pytest.mark.parametrize(
        "page_number",
        [
            "1",
            1.0,
            1.5,
            True,
            False,
            None,
            [],
            {},
        ],
    )
    def test_rejects_non_integer_page_numbers(
        self,
        page_number,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PageGroundTruth.model_validate(
                make_page_data(page_number=page_number)
            )

        assert_validation_error(
            exc_info.value,
            location=("page_number",),
            error_type="int_type",
        )

    @pytest.mark.parametrize(
        "text",
        [
            None,
            123,
            1.5,
            True,
            b"Python",
            [],
            {},
        ],
    )
    def test_rejects_non_string_reference_text(self, text):
        with pytest.raises(ValidationError) as exc_info:
            PageGroundTruth.model_validate(
                make_page_data(expected_text=text)
            )

        assert_validation_error(
            exc_info.value,
            location=("expected_text",),
            error_type="string_type",
        )

    @pytest.mark.parametrize(
        "field",
        [
            "page_number",
            "expected_text",
        ],
    )
    def test_rejects_missing_required_fields(
        self,
        valid_page_data,
        field,
    ):
        del valid_page_data[field]

        with pytest.raises(ValidationError) as exc_info:
            PageGroundTruth.model_validate(
                valid_page_data
            )

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="missing",
        )

    def test_rejects_unknown_fields(self, valid_page_data):
        valid_page_data["unknown_field"] = "unexpected"

        with pytest.raises(ValidationError) as exc_info:
            PageGroundTruth.model_validate(
                valid_page_data
            )

        assert_validation_error(
            exc_info.value,
            location=("unknown_field",),
            error_type="extra_forbidden",
        )

    @pytest.mark.parametrize(
        "field",
        [
            "character_count",
            "word_count",
            "has_text",
            "is_empty",
        ],
    )
    def test_rejects_computed_properties_as_input(
        self,
        valid_page_data,
        field,
    ):
        valid_page_data[field] = 999

        with pytest.raises(ValidationError) as exc_info:
            PageGroundTruth.model_validate(
                valid_page_data
            )

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="extra_forbidden",
        )

    @pytest.mark.parametrize(
        "field, value",
        [
            ("page_number", 2),
            ("expected_text", "Modified"),
        ],
    )
    def test_model_is_frozen(
        self,
        valid_page_data,
        field,
        value,
    ):
        page = PageGroundTruth.model_validate(
            valid_page_data
        )

        with pytest.raises(ValidationError) as exc_info:
            setattr(page, field, value)

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="frozen_instance",
        )

    @pytest.mark.parametrize(
        "text",
        [
            "",
            "Software Engineer",
            "מהנדס תוכנה",
            "Python \U0001F680",
            "  Python\tReact\n",
        ],
    )
    def test_json_round_trip(self, text):
        original = PageGroundTruth.model_validate(
            make_page_data(expected_text=text)
        )

        serialized = original.model_dump_json()

        restored = PageGroundTruth.model_validate_json(
            serialized
        )

        assert restored == original
        assert restored.expected_text == text

    def test_model_dump_contains_only_schema_fields(
        self,
        valid_page_data,
    ):
        page = PageGroundTruth.model_validate(
            valid_page_data
        )

        assert page.model_dump() == valid_page_data

        assert set(page.model_dump()) == {
            "page_number",
            "expected_text",
        }

    def test_original_input_is_not_modified(
        self,
        valid_page_data,
    ):
        original_data = deepcopy(valid_page_data)

        PageGroundTruth.model_validate(valid_page_data)

        assert valid_page_data == original_data

    def test_json_schema_contract(self):
        schema = PageGroundTruth.model_json_schema()

        assert set(schema["required"]) == {
            "page_number",
            "expected_text",
        }

        assert schema["additionalProperties"] is False

        assert (
            schema["properties"]["page_number"]["minimum"]
            == 1
        )

        assert (
            schema["properties"]["page_number"]["type"]
            == "integer"
        )

        assert (
            schema["properties"]["expected_text"]["type"]
            == "string"
        )

# ============================================================
# ReadingOrderBlock unit tests
# ============================================================


class TestReadingOrderBlock:
    """Test reading order block contracts."""

    @pytest.mark.parametrize(
        "block_type",
        [
            "header",
            "heading",
            "paragraph",
            "list_item",
            "table_cell",
            "sidebar",
            "footer",
            "caption",
            "other",
        ],
    )
    def test_valid_block_types(self, block_type):
        block = ReadingOrderBlock.model_validate(
            make_block_data(block_type=block_type)
        )

        assert block.block_type.value == block_type

    @pytest.mark.parametrize(
        "block_id",
        [
            "block_0000",
            "block_0001",
            "block_0123",
            "block_9999",
        ],
    )
    def test_valid_block_identifiers(self, block_id):
        block = ReadingOrderBlock.model_validate(
            make_block_data(block_id=block_id)
        )

        assert block.block_id == block_id

    @pytest.mark.parametrize(
        "page_number",
        [1, 2, 50, 51, 1000],
    )
    def test_valid_page_numbers(self, page_number):
        block = ReadingOrderBlock.model_validate(
            make_block_data(page_number=page_number)
        )

        assert block.page_number == page_number

    @pytest.mark.parametrize(
        "text, start, expected_length",
        [
            ("Python", 0, 6),
            ("React", 7, 5),
            ("שלום", 10, 4),
            ("AI \U0001F680", 20, 4),
            ("e\u0301", 30, 2),
            ("  Python  ", 40, 10),
            ("C++", 100, 3),
            ("Python\nReact", 200, 12),
        ],
    )
    def test_valid_text_and_offsets(
        self,
        text,
        start,
        expected_length,
    ):
        block = ReadingOrderBlock.model_validate(
            make_block_data(
                expected_text=text,
                start_offset=start,
            )
        )

        assert block.expected_text == text
        assert block.start_offset == start
        assert block.end_offset == start + expected_length
        assert block.character_count == expected_length
    @pytest.mark.parametrize(
        "block_id",
        [
            "",
            "block_1",
            "block_00001",
            "BLOCK_0001",
            "block_abcd",
            "pdf_0001",
            " block_0001",
            "block_0001 ",
        ],
    )
    def test_rejects_invalid_block_identifiers(
        self,
        block_id,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(
                make_block_data(block_id=block_id)
            )

        assert_validation_error(
            exc_info.value,
            location=("block_id",),
            error_type="string_pattern_mismatch",
        )

    @pytest.mark.parametrize(
        "block_id",
        [None, 123, True, b"block_0001", [], {}],
    )
    def test_rejects_non_string_block_identifiers(
        self,
        block_id,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(
                make_block_data(block_id=block_id)
            )

        assert_validation_error(
            exc_info.value,
            location=("block_id",),
            error_type="string_type",
        )

    @pytest.mark.parametrize(
        "block_type",
        [
            "unknown",
            "invalid",
            "PARAGRAPH",
            "",
            None,
            123,
        ],
    )
    def test_rejects_invalid_block_types(
        self,
        block_type,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(
                make_block_data(block_type=block_type)
            )

        assert_validation_error(
            exc_info.value,
            location=("block_type",),
            error_type="enum",
        )
    @pytest.mark.parametrize(
        "page_number",
        [0, -1, -100],
    )
    def test_rejects_non_positive_page_numbers(
        self,
        page_number,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(
                make_block_data(page_number=page_number)
            )

        assert_validation_error(
            exc_info.value,
            location=("page_number",),
            error_type="greater_than_equal",
        )

    @pytest.mark.parametrize(
        "page_number",
        ["1", 1.0, True, False, None],
    )
    def test_rejects_non_integer_page_numbers(
        self,
        page_number,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(
                make_block_data(page_number=page_number)
            )

        assert_validation_error(
            exc_info.value,
            location=("page_number",),
            error_type="int_type",
        )

    @pytest.mark.parametrize(
        "text",
        ["", " ", "\t", "\n", "\u00a0\u2003"],
    )
    def test_rejects_blank_block_text(self, text):
        data = make_block_data()
        data["expected_text"] = text

        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(data)

        assert_validation_error(
            exc_info.value,
            error_type="value_error",
        )

    @pytest.mark.parametrize(
        "text",
        [None, 123, True, b"Python", [], {}],
    )
    def test_rejects_non_string_block_text(self, text):
        data = make_block_data()
        data["expected_text"] = text

        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=("expected_text",),
            error_type="string_type",
        )
    @pytest.mark.parametrize(
        "field, value",
        [
            ("start_offset", -1),
            ("start_offset", -100),
            ("end_offset", 0),
            ("end_offset", -1),
        ],
    )
    def test_rejects_out_of_range_offsets(
        self,
        field,
        value,
    ):
        data = make_block_data()
        data[field] = value

        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="greater_than_equal",
        )

    @pytest.mark.parametrize(
        "field",
        ["start_offset", "end_offset"],
    )
    @pytest.mark.parametrize(
        "value",
        ["1", 1.0, 1.5, True, False, None],
    )
    def test_rejects_non_integer_offsets(
        self,
        field,
        value,
    ):
        data = make_block_data()
        data[field] = value

        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="int_type",
        )

    @pytest.mark.parametrize(
        "start, end",
        [
            (5, 5),
            (10, 5),
            (100, 1),
        ],
    )
    def test_rejects_invalid_offset_order(
        self,
        start,
        end,
    ):
        data = make_block_data()
        data["start_offset"] = start
        data["end_offset"] = end

        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=(),
            error_type="value_error",
        )

    @pytest.mark.parametrize(
        "start, end",
        [
            (0, 5),
            (0, 7),
            (10, 15),
            (10, 17),
        ],
    )
    def test_rejects_offset_length_mismatch(
        self,
        start,
        end,
    ):
        data = make_block_data(expected_text="Python")
        data["start_offset"] = start
        data["end_offset"] = end

        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=(),
            error_type="value_error",
        )
    @pytest.mark.parametrize(
        "field",
        [
            "block_id",
            "page_number",
            "block_type",
            "expected_text",
            "start_offset",
            "end_offset",
        ],
    )
    def test_rejects_missing_fields(
        self,
        valid_block_data,
        field,
    ):
        del valid_block_data[field]

        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(
                valid_block_data
            )

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="missing",
        )

    @pytest.mark.parametrize(
        "field",
        ["unknown_field", "character_count"],
    )
    def test_rejects_extra_fields(
        self,
        valid_block_data,
        field,
    ):
        valid_block_data[field] = 100

        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderBlock.model_validate(
                valid_block_data
            )

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="extra_forbidden",
        )

    @pytest.mark.parametrize(
        "field, value",
        [
            ("block_id", "block_0002"),
            ("page_number", 2),
            ("block_type", "heading"),
            ("expected_text", "React"),
            ("start_offset", 10),
            ("end_offset", 20),
        ],
    )
    def test_model_is_frozen(
        self,
        valid_block_data,
        field,
        value,
    ):
        block = ReadingOrderBlock.model_validate(
            valid_block_data
        )

        with pytest.raises(ValidationError) as exc_info:
            setattr(block, field, value)

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="frozen_instance",
        )

    @pytest.mark.parametrize(
        "text",
        [
            "Python",
            "שלום",
            "כישורים: Python",
            "AI \U0001F680",
        ],
    )
    def test_json_round_trip(self, text):
        original = ReadingOrderBlock.model_validate(
            make_block_data(expected_text=text)
        )

        restored = ReadingOrderBlock.model_validate_json(
            original.model_dump_json()
        )

        assert restored == original

    def test_original_input_is_not_modified(
        self,
        valid_block_data,
    ):
        original = deepcopy(valid_block_data)

        ReadingOrderBlock.model_validate(
            valid_block_data
        )

        assert valid_block_data == original

    def test_json_schema_contract(self):
        schema = ReadingOrderBlock.model_json_schema()

        assert schema["additionalProperties"] is False

        assert set(schema["required"]) == {
            "block_id",
            "page_number",
            "block_type",
            "expected_text",
            "start_offset",
            "end_offset",
        }
# ============================================================
# ReadingOrderSequence unit tests
# ============================================================


class TestReadingOrderSequence:
    """Test alternative reading order sequences."""

    @pytest.mark.parametrize(
        "block_ids",
        [
            ["block_0001"],
            ["block_0001", "block_0002"],
            ["block_0003", "block_0001", "block_0002"],
            ["block_9999", "block_0000"],
        ],
    )
    def test_valid_sequences(self, block_ids):
        sequence = ReadingOrderSequence.model_validate({
            "block_ids": block_ids,
        })

        assert sequence.block_ids == tuple(block_ids)
        assert sequence.block_count == len(block_ids)

    def test_accepts_tuple_input(self):
        block_ids = (
            "block_0002",
            "block_0001",
        )

        sequence = ReadingOrderSequence.model_validate({
            "block_ids": block_ids,
        })

        assert sequence.block_ids == block_ids

    @pytest.mark.parametrize(
        "block_ids",
        [[], ()],
    )
    def test_rejects_empty_sequences(self, block_ids):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderSequence.model_validate({
                "block_ids": block_ids,
            })

        assert_validation_error(
            exc_info.value,
            location=("block_ids",),
            error_type="too_short",
        )

    @pytest.mark.parametrize(
        "block_ids",
        [
            ["block_0001", "block_0001"],
            [
                "block_0001",
                "block_0002",
                "block_0001",
            ],
            ["block_0002", "block_0002", "block_0002"],
        ],
    )
    def test_rejects_duplicate_block_ids(self, block_ids):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderSequence.model_validate({
                "block_ids": block_ids,
            })

        assert_validation_error(
            exc_info.value,
            location=("block_ids",),
            error_type="value_error",
        )

    @pytest.mark.parametrize(
        "block_id",
        [
            "invalid",
            "block_1",
            "BLOCK_0001",
            "",
        ],
    )
    def test_rejects_invalid_nested_identifiers(
        self,
        block_id,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderSequence.model_validate({
                "block_ids": ["block_0001", block_id],
            })

        assert_validation_error(
            exc_info.value,
            location=("block_ids", 1),
            error_type="string_pattern_mismatch",
        )

    @pytest.mark.parametrize(
        "block_id",
        [None, 123, True, b"block_0002"],
    )
    def test_rejects_non_string_nested_identifiers(
        self,
        block_id,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderSequence.model_validate({
                "block_ids": ["block_0001", block_id],
            })

        assert_validation_error(
            exc_info.value,
            location=("block_ids", 1),
            error_type="string_type",
        )

    @pytest.mark.parametrize(
        "block_ids",
        [None, 123, True, "block_0001", {}],
    )
    def test_rejects_invalid_collection_types(
        self,
        block_ids,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderSequence.model_validate({
                "block_ids": block_ids,
            })

        assert_validation_error(
            exc_info.value,
            location=("block_ids",),
            error_type="tuple_type",
        )

    def test_rejects_missing_block_ids(self):
        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderSequence.model_validate({})

        assert_validation_error(
            exc_info.value,
            location=("block_ids",),
            error_type="missing",
        )

    @pytest.mark.parametrize(
        "field",
        ["unknown_field", "block_count"],
    )
    def test_rejects_extra_fields(
        self,
        valid_sequence_data,
        field,
    ):
        valid_sequence_data[field] = 100

        with pytest.raises(ValidationError) as exc_info:
            ReadingOrderSequence.model_validate(
                valid_sequence_data
            )

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="extra_forbidden",
        )

    def test_model_is_frozen(self, valid_sequence_data):
        sequence = ReadingOrderSequence.model_validate(
            valid_sequence_data
        )

        with pytest.raises(ValidationError) as exc_info:
            sequence.block_ids = ("block_0003",)

        assert_validation_error(
            exc_info.value,
            location=("block_ids",),
            error_type="frozen_instance",
        )

    def test_collection_is_immutable(
        self,
        valid_sequence_data,
    ):
        sequence = ReadingOrderSequence.model_validate(
            valid_sequence_data
        )

        assert isinstance(sequence.block_ids, tuple)

        with pytest.raises(TypeError):
            sequence.block_ids[0] = "block_0003"

    def test_input_collection_is_independent(
        self,
        valid_sequence_data,
    ):
        sequence = ReadingOrderSequence.model_validate(
            valid_sequence_data
        )

        valid_sequence_data["block_ids"].append(
            "block_0003"
        )

        assert sequence.block_ids == (
            "block_0001",
            "block_0002",
        )

    def test_json_round_trip(self, valid_sequence_data):
        original = ReadingOrderSequence.model_validate(
            valid_sequence_data
        )

        restored = (
            ReadingOrderSequence.model_validate_json(
                original.model_dump_json()
            )
        )

        assert restored == original

    def test_json_schema_contract(self):
        schema = ReadingOrderSequence.model_json_schema()

        assert schema["additionalProperties"] is False
        assert schema["required"] == ["block_ids"]

        assert (
            schema["properties"]["block_ids"]["minItems"]
            == 1
        )

# ============================================================
# RequiredPhrase unit tests
# ============================================================


class TestRequiredPhrase:
    """Test required phrase reference contracts."""

    @pytest.mark.parametrize(
        "text",
        [
            "Python",
            "React",
            "FastAPI",
            "C++",
            "C#",
            "Node.js",
            "Software Engineer",
            "מהנדס תוכנה",
            "כישורים: Python",
            "2023-2026",
            "developer@example.com",
            "AI \U0001F680",
            "Cafe\u0301",
        ],
    )
    def test_valid_phrase_text(self, text):
        phrase = RequiredPhrase.model_validate(
            make_phrase_data(text=text)
        )

        assert phrase.text == text

    @pytest.mark.parametrize(
        "matching_mode",
        [
            "exact",
            "case_insensitive",
            "normalized",
        ],
    )
    def test_valid_matching_modes(self, matching_mode):
        phrase = RequiredPhrase.model_validate(
            make_phrase_data(
                matching_mode=matching_mode
            )
        )

        assert phrase.matching_mode.value == matching_mode

    @pytest.mark.parametrize(
        "page_number",
        [None, 1, 2, 50, 51, 1000],
    )
    def test_valid_page_scope(self, page_number):
        phrase = RequiredPhrase.model_validate(
            make_phrase_data(page_number=page_number)
        )

        assert phrase.page_number == page_number

    @pytest.mark.parametrize(
        "min_occurrences",
        [1, 2, 10, 100],
    )
    def test_valid_occurrence_counts(
        self,
        min_occurrences,
    ):
        phrase = RequiredPhrase.model_validate(
            make_phrase_data(
                min_occurrences=min_occurrences
            )
        )

        assert phrase.min_occurrences == min_occurrences

    def test_valid_skill_category(self):
        phrase = RequiredPhrase.model_validate(
            make_phrase_data(category="skill")
        )

        assert phrase.category.value == "skill"
    @pytest.mark.parametrize(
        "text",
        [
            "",
            " ",
            "   ",
            "\t",
            "\n",
            "\r\n",
            "\u00a0\u2003",
        ],
    )
    def test_rejects_blank_phrase_text(self, text):
        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                make_phrase_data(text=text)
            )

        assert_validation_error(
            exc_info.value,
            location=("text",),
        )

    @pytest.mark.parametrize(
        "text",
        [
            None,
            123,
            1.5,
            True,
            b"Python",
            [],
            {},
        ],
    )
    def test_rejects_non_string_phrase_text(self, text):
        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                make_phrase_data(text=text)
            )

        assert_validation_error(
            exc_info.value,
            location=("text",),
            error_type="string_type",
        )
    @pytest.mark.parametrize(
        "category",
        [
            "",
            "invalid_category",
            "SKILL",
            None,
            123,
            True,
        ],
    )
    def test_rejects_invalid_categories(self, category):
        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                make_phrase_data(category=category)
            )

        assert_validation_error(
            exc_info.value,
            location=("category",),
            error_type="enum",
        )

    @pytest.mark.parametrize(
        "matching_mode",
        [
            "",
            "invalid",
            "EXACT",
            "fuzzy",
            None,
            123,
            True,
        ],
    )
    def test_rejects_invalid_matching_modes(
        self,
        matching_mode,
    ):
        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                make_phrase_data(
                    matching_mode=matching_mode
                )
            )

        assert_validation_error(
            exc_info.value,
            location=("matching_mode",),
            error_type="enum",
        )
    @pytest.mark.parametrize(
        "page_number",
        [0, -1, -100],
    )
    def test_rejects_non_positive_page_numbers(
        self,
        page_number,
    ):
        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                make_phrase_data(
                    page_number=page_number
                )
            )

        assert_validation_error(
            exc_info.value,
            location=("page_number",),
            error_type="greater_than_equal",
        )

    @pytest.mark.parametrize(
        "page_number",
        ["1", 1.0, 1.5, True, False, [], {}],
    )
    def test_rejects_non_integer_page_numbers(
        self,
        page_number,
    ):
        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                make_phrase_data(
                    page_number=page_number
                )
            )

        assert_validation_error(
            exc_info.value,
            location=("page_number",),
            error_type="int_type",
        )

    @pytest.mark.parametrize(
        "min_occurrences",
        [0, -1, -100],
    )
    def test_rejects_non_positive_occurrence_counts(
        self,
        min_occurrences,
    ):
        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                make_phrase_data(
                    min_occurrences=min_occurrences
                )
            )

        assert_validation_error(
            exc_info.value,
            location=("min_occurrences",),
            error_type="greater_than_equal",
        )

    @pytest.mark.parametrize(
        "min_occurrences",
        ["1", 1.0, 1.5, True, False, None, [], {}],
    )
    def test_rejects_non_integer_occurrence_counts(
        self,
        min_occurrences,
    ):
        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                make_phrase_data(
                    min_occurrences=min_occurrences
                )
            )

        assert_validation_error(
            exc_info.value,
            location=("min_occurrences",),
            error_type="int_type",
        )
    def test_default_page_scope(self, valid_phrase_data):
        del valid_phrase_data["page_number"]

        phrase = RequiredPhrase.model_validate(
            valid_phrase_data
        )

        assert phrase.page_number is None

    def test_default_occurrence_count(
        self,
        valid_phrase_data,
    ):
        del valid_phrase_data["min_occurrences"]

        phrase = RequiredPhrase.model_validate(
            valid_phrase_data
        )

        assert phrase.min_occurrences == 1

    @pytest.mark.parametrize(
        "field",
        ["text", "category"],
    )
    def test_rejects_missing_required_fields(
        self,
        valid_phrase_data,
        field,
    ):
        del valid_phrase_data[field]

        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                valid_phrase_data
            )

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="missing",
        )

    @pytest.mark.parametrize(
        "field",
        [
            "unknown_field",
            "actual_occurrences",
            "confidence",
        ],
    )
    def test_rejects_extra_fields(
        self,
        valid_phrase_data,
        field,
    ):
        valid_phrase_data[field] = 100

        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                valid_phrase_data
            )

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="extra_forbidden",
        )
    @pytest.mark.parametrize(
        "field, value",
        [
            ("text", "React"),
            ("category", "other"),
            ("page_number", 2),
            ("matching_mode", "normalized"),
            ("min_occurrences", 3),
        ],
    )
    def test_model_is_frozen(
        self,
        valid_phrase_data,
        field,
        value,
    ):
        phrase = RequiredPhrase.model_validate(
            valid_phrase_data
        )

        with pytest.raises(ValidationError) as exc_info:
            setattr(phrase, field, value)

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="frozen_instance",
        )

    @pytest.mark.parametrize(
        "text",
        [
            "Python",
            "שלום",
            "כישורים: Python",
            "AI \U0001F680",
        ],
    )
    @pytest.mark.parametrize(
        "matching_mode",
        [
            "exact",
            "case_insensitive",
            "normalized",
        ],
    )
    def test_json_round_trip(
        self,
        text,
        matching_mode,
    ):
        original = RequiredPhrase.model_validate(
            make_phrase_data(
                text=text,
                matching_mode=matching_mode,
                page_number=2,
                min_occurrences=3,
            )
        )

        restored = RequiredPhrase.model_validate_json(
            original.model_dump_json()
        )

        assert restored == original

    def test_original_input_is_not_modified(
        self,
        valid_phrase_data,
    ):
        original = deepcopy(valid_phrase_data)

        RequiredPhrase.model_validate(
            valid_phrase_data
        )

        assert valid_phrase_data == original

    def test_json_schema_contract(self):
        schema = RequiredPhrase.model_json_schema()

        assert schema["additionalProperties"] is False

        assert set(schema["properties"]) == {
            "text",
            "category",
            "page_number",
            "matching_mode",
            "matching_scope",
            "min_occurrences",
        }

        assert (
            schema["properties"]["matching_scope"]["default"]
            == "whole_phrase"
        )

        assert (
            schema["properties"]["min_occurrences"]["minimum"]
            == 1
        )

# ============================================================
# ExpectedWarning unit tests
# ============================================================

class TestExpectedWarning:
    """Test expected extraction warning contracts."""

    @pytest.mark.parametrize(
        "code",
        list(ExtractionWarningCode),
    )
    def test_valid_warning_codes(self, code):
        warning = ExpectedWarning.model_validate(
            make_warning_data(code=code.value)
        )

        assert warning.code == code

    def test_warning_code_count(self):
        assert len(ExtractionWarningCode) == 12

    @pytest.mark.parametrize(
        "page_number",
        [None, 1, 2, 50, 51, 1000],
    )
    def test_valid_page_scope(self, page_number):
        warning = ExpectedWarning.model_validate(
            make_warning_data(
                page_number=page_number
            )
        )

        assert warning.page_number == page_number

    def test_default_page_scope(self):
        warning = ExpectedWarning.model_validate({
            "code": "empty_page",
        })

        assert warning.page_number is None
    @pytest.mark.parametrize(
        "code",
        [
            "",
            "invalid_warning",
            "EMPTY_PAGE",
            None,
            123,
            True,
        ],
    )
    def test_rejects_invalid_warning_codes(self, code):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedWarning.model_validate(
                make_warning_data(code=code)
            )

        assert_validation_error(
            exc_info.value,
            location=("code",),
            error_type="enum",
        )

    @pytest.mark.parametrize(
        "page_number",
        [0, -1, -100],
    )
    def test_rejects_non_positive_page_numbers(
        self,
        page_number,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedWarning.model_validate(
                make_warning_data(
                    page_number=page_number
                )
            )

        assert_validation_error(
            exc_info.value,
            location=("page_number",),
            error_type="greater_than_equal",
        )

    @pytest.mark.parametrize(
        "page_number",
        ["1", 1.0, 1.5, True, False, [], {}],
    )
    def test_rejects_non_integer_page_numbers(
        self,
        page_number,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedWarning.model_validate(
                make_warning_data(
                    page_number=page_number
                )
            )

        assert_validation_error(
            exc_info.value,
            location=("page_number",),
            error_type="int_type",
        )

    def test_rejects_missing_warning_code(self):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedWarning.model_validate({})

        assert_validation_error(
            exc_info.value,
            location=("code",),
            error_type="missing",
        )

    @pytest.mark.parametrize(
        "field",
        ["unknown_field", "message", "severity"],
    )
    def test_rejects_extra_fields(self, field):
        data = make_warning_data()
        data[field] = "unexpected"

        with pytest.raises(ValidationError) as exc_info:
            ExpectedWarning.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="extra_forbidden",
        )
    @pytest.mark.parametrize(
        "field, value",
        [
            ("code", "complex_layout"),
            ("page_number", 2),
        ],
    )
    def test_model_is_frozen(self, field, value):
        warning = ExpectedWarning.model_validate(
            make_warning_data()
        )

        with pytest.raises(ValidationError) as exc_info:
            setattr(warning, field, value)

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="frozen_instance",
        )

    @pytest.mark.parametrize(
        "code",
        list(ExtractionWarningCode),
    )
    @pytest.mark.parametrize(
        "page_number",
        [None, 1],
    )
    def test_json_round_trip(
        self,
        code,
        page_number,
    ):
        original = ExpectedWarning.model_validate(
            make_warning_data(
                code=code.value,
                page_number=page_number,
            )
        )

        restored = ExpectedWarning.model_validate_json(
            original.model_dump_json()
        )

        assert restored == original

    def test_original_input_is_not_modified(self):
        data = make_warning_data()
        original = deepcopy(data)

        ExpectedWarning.model_validate(data)

        assert data == original

    def test_json_schema_contract(self):
        schema = ExpectedWarning.model_json_schema()

        assert schema["additionalProperties"] is False

        assert set(schema["properties"]) == {
            "code",
            "page_number",
        }

        assert schema["required"] == ["code"]
# ============================================================
# ExpectedOutcome unit tests
# ============================================================


class TestExpectedOutcome:
    """Test expected extraction outcome contracts."""

    def test_success_without_warnings(self):
        outcome = ExpectedOutcome.model_validate(
            make_outcome_data()
        )

        assert outcome.status.value == "success"
        assert outcome.error_code is None
        assert outcome.warnings == ()
        assert outcome.is_successful is True
        assert outcome.has_warnings is False
        assert outcome.warning_count == 0

    @pytest.mark.parametrize(
        "warning_count",
        [1, 2, 5],
    )
    def test_success_with_warnings(
        self,
        warning_count,
    ):
        warnings = [
            make_warning_data(page_number=index)
            for index in range(1, warning_count + 1)
        ]

        outcome = ExpectedOutcome.model_validate(
            make_outcome_data(
                status="success_with_warnings",
                warnings=warnings,
            )
        )

        assert (
            outcome.status.value
            == "success_with_warnings"
        )

        assert outcome.error_code is None
        assert outcome.is_successful is True
        assert outcome.has_warnings is True
        assert outcome.warning_count == warning_count

    @pytest.mark.parametrize(
        "error_code",
        sorted(EXTRACTION_ERROR_CODES),
    )
    @pytest.mark.parametrize(
        "with_warnings",
        [False, True],
    )
    def test_valid_failure_outcomes(
        self,
        error_code,
        with_warnings,
    ):
        warnings = (
            [make_warning_data()]
            if with_warnings
            else []
        )

        outcome = ExpectedOutcome.model_validate(
            make_outcome_data(
                status="failure",
                error_code=error_code.value,
                warnings=warnings,
            )
        )

        assert outcome.status.value == "failure"
        assert outcome.error_code == error_code
        assert outcome.is_successful is False
        assert outcome.has_warnings == with_warnings
        assert outcome.warning_count == len(warnings)

    def test_supported_extraction_error_codes(self):
        assert EXTRACTION_ERROR_CODES == {
            AnalysisErrorCode.NO_EXTRACTABLE_TEXT,
            AnalysisErrorCode.TEXT_EXTRACTION_FAILED,
            AnalysisErrorCode.TEXT_LIMIT_EXCEEDED,
        }
    @pytest.mark.parametrize(
        "status",
        [
            "success",
            "success_with_warnings",
            "failure",
        ],
    )
    @pytest.mark.parametrize(
        "has_error",
        [False, True],
    )
    @pytest.mark.parametrize(
        "has_warnings",
        [False, True],
    )
    def test_outcome_consistency_matrix(
        self,
        status,
        has_error,
        has_warnings,
    ):
        data = make_outcome_data(
            status=status,
            error_code=(
                "TEXT_EXTRACTION_FAILED"
                if has_error
                else None
            ),
            warnings=(
                [make_warning_data()]
                if has_warnings
                else []
            ),
        )

        if status == "success":
            valid = not has_error and not has_warnings
        elif status == "success_with_warnings":
            valid = not has_error and has_warnings
        else:
            valid = has_error

        if valid:
            outcome = ExpectedOutcome.model_validate(
                data
            )

            assert outcome.status.value == status

        else:
            with pytest.raises(
                ValidationError
            ) as exc_info:
                ExpectedOutcome.model_validate(data)

            assert_validation_error(
                exc_info.value,
                location=(),
                error_type="value_error",
            )

    @pytest.mark.parametrize(
        "status",
        ["success", "success_with_warnings"],
    )
    def test_success_rejects_error_code(self, status):
        data = make_outcome_data(
            status=status,
            error_code="TEXT_EXTRACTION_FAILED",
            warnings=(
                [make_warning_data()]
                if status == "success_with_warnings"
                else []
            ),
        )

        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=(),
            error_type="value_error",
            message=(
                "Successful extraction cannot "
                "have an error code."
            ),
        )

    def test_failure_requires_error_code(self):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(
                make_outcome_data(status="failure")
            )

        assert_validation_error(
            exc_info.value,
            location=(),
            error_type="value_error",
            message=(
                "Failed extraction requires "
                "an error code."
            ),
        )

    def test_success_rejects_warnings(self):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(
                make_outcome_data(
                    warnings=[make_warning_data()]
                )
            )

        assert_validation_error(
            exc_info.value,
            location=(),
            error_type="value_error",
            message=(
                "Success status cannot contain warnings."
            ),
        )

    def test_warning_status_requires_warnings(self):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(
                make_outcome_data(
                    status="success_with_warnings"
                )
            )

        assert_validation_error(
            exc_info.value,
            location=(),
            error_type="value_error",
            message=(
                "Success with warnings requires warnings."
            ),
        )
    @pytest.mark.parametrize(
        "status",
        [
            "",
            "invalid",
            "SUCCESS",
            "pending",
            "processing",
            "completed",
            None,
            123,
            True,
        ],
    )
    def test_rejects_invalid_statuses(self, status):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(
                make_outcome_data(status=status)
            )

        assert_validation_error(
            exc_info.value,
            location=("status",),
            error_type="enum",
        )

    @pytest.mark.parametrize(
        "error_code",
        sorted(
            set(AnalysisErrorCode)
            - EXTRACTION_ERROR_CODES
        ),
    )
    def test_rejects_unrelated_analysis_error_codes(
        self,
        error_code,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(
                make_outcome_data(
                    status="failure",
                    error_code=error_code.value,
                )
            )

        assert_validation_error(
            exc_info.value,
            location=("error_code",),
            error_type="value_error",
            message=(
                "Error code is not relevant "
                "to PDF extraction."
            ),
        )

    @pytest.mark.parametrize(
        "error_code",
        [
            "",
            "UNKNOWN_ERROR",
            "text_extraction_failed",
            123,
            True,
        ],
    )
    def test_rejects_invalid_error_codes(
        self,
        error_code,
    ):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(
                make_outcome_data(
                    status="failure",
                    error_code=error_code,
                )
            )

        assert_validation_error(
            exc_info.value,
            location=("error_code",),
            error_type="enum",
        )
    @pytest.mark.parametrize(
        "page_number",
        [None, 1, 50],
    )
    def test_rejects_duplicate_warnings(
        self,
        page_number,
    ):
        warning = make_warning_data(
            page_number=page_number
        )

        data = make_outcome_data(
            status="success_with_warnings",
            warnings=[warning, deepcopy(warning)],
        )

        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=("warnings",),
            error_type="value_error",
            message="Expected warnings must be unique.",
        )

    @pytest.mark.parametrize(
        "warnings",
        [
            [
                make_warning_data(page_number=1),
                make_warning_data(page_number=2),
            ],
            [
                make_warning_data(page_number=None),
                make_warning_data(page_number=1),
            ],
            [
                make_warning_data(
                    code="empty_page",
                    page_number=1,
                ),
                make_warning_data(
                    code="complex_layout",
                    page_number=1,
                ),
            ],
        ],
    )
    def test_accepts_distinct_warnings(self, warnings):
        outcome = ExpectedOutcome.model_validate(
            make_outcome_data(
                status="success_with_warnings",
                warnings=warnings,
            )
        )

        assert outcome.warning_count == 2

    def test_preserves_warning_order(self):
        warnings = [
            make_warning_data(
                code="complex_layout",
                page_number=2,
            ),
            make_warning_data(
                code="empty_page",
                page_number=1,
            ),
        ]

        outcome = ExpectedOutcome.model_validate(
            make_outcome_data(
                status="success_with_warnings",
                warnings=warnings,
            )
        )

        assert outcome.warnings[0].page_number == 2
        assert outcome.warnings[1].page_number == 1

    @pytest.mark.parametrize(
        "warnings",
        [None, 123, True, "empty_page", {}],
    )
    def test_rejects_invalid_warning_collections(
        self,
        warnings,
    ):
        data = make_outcome_data(
            status="success_with_warnings"
        )

        data["warnings"] = warnings

        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=("warnings",),
            error_type="tuple_type",
        )

    @pytest.mark.parametrize(
        "warning, field, error_type",
        [
            (
                {"code": "invalid"},
                "code",
                "enum",
            ),
            (
                {"code": "empty_page", "page_number": 0},
                "page_number",
                "greater_than_equal",
            ),
            (
                {"code": "empty_page", "page_number": "1"},
                "page_number",
                "int_type",
            ),
            (
                {},
                "code",
                "missing",
            ),
            (
                {"code": "empty_page", "extra": True},
                "extra",
                "extra_forbidden",
            ),
        ],
    )
    def test_rejects_invalid_nested_warnings(
        self,
        warning,
        field,
        error_type,
    ):
        data = make_outcome_data(
            status="success_with_warnings",
            warnings=[warning],
        )

        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=("warnings", 0, field),
            error_type=error_type,
        )
    def test_default_optional_fields(self):
        outcome = ExpectedOutcome.model_validate({
            "status": "success",
        })

        assert outcome.error_code is None
        assert outcome.warnings == ()

    def test_rejects_missing_status(self):
        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate({})

        assert_validation_error(
            exc_info.value,
            location=("status",),
            error_type="missing",
        )

    @pytest.mark.parametrize(
        "field",
        [
            "unknown_field",
            "is_successful",
            "has_warnings",
            "warning_count",
        ],
    )
    def test_rejects_extra_fields(self, field):
        data = make_outcome_data()
        data[field] = True

        with pytest.raises(ValidationError) as exc_info:
            ExpectedOutcome.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="extra_forbidden",
        )

    def test_json_schema_contract(self):
        schema = ExpectedOutcome.model_json_schema()

        assert schema["additionalProperties"] is False

        assert set(schema["properties"]) == {
            "status",
            "error_code",
            "warnings",
        }

        assert schema["required"] == ["status"]

        assert (
            schema["properties"]["warnings"]["type"]
            == "array"
        )
    @pytest.mark.parametrize(
        "field, value",
        [
            ("status", "failure"),
            ("error_code", "TEXT_EXTRACTION_FAILED"),
            ("warnings", ()),
        ],
    )
    def test_model_is_frozen(self, field, value):
        outcome = ExpectedOutcome.model_validate(
            make_outcome_data()
        )

        with pytest.raises(ValidationError) as exc_info:
            setattr(outcome, field, value)

        assert_validation_error(
            exc_info.value,
            location=(field,),
            error_type="frozen_instance",
        )

    def test_warning_collection_is_immutable(self):
        outcome = ExpectedOutcome.model_validate(
            make_outcome_data(
                status="success_with_warnings",
                warnings=[make_warning_data()],
            )
        )

        assert isinstance(outcome.warnings, tuple)

        with pytest.raises(TypeError):
            outcome.warnings[0] = None

    def test_nested_warning_is_frozen(self):
        outcome = ExpectedOutcome.model_validate(
            make_outcome_data(
                status="success_with_warnings",
                warnings=[make_warning_data()],
            )
        )

        with pytest.raises(ValidationError) as exc_info:
            outcome.warnings[0].page_number = 2

        assert_validation_error(
            exc_info.value,
            location=("page_number",),
            error_type="frozen_instance",
        )

    def test_input_collection_is_independent(self):
        data = make_outcome_data(
            status="success_with_warnings",
            warnings=[make_warning_data(page_number=1)],
        )

        outcome = ExpectedOutcome.model_validate(data)

        data["warnings"][0]["page_number"] = 99
        data["warnings"].append(
            make_warning_data(page_number=2)
        )

        assert outcome.warning_count == 1
        assert outcome.warnings[0].page_number == 1

    @pytest.mark.parametrize(
        "data",
        [
            make_outcome_data(),
            make_outcome_data(
                status="success_with_warnings",
                warnings=[make_warning_data()],
            ),
            make_outcome_data(
                status="failure",
                error_code="NO_EXTRACTABLE_TEXT",
            ),
            make_outcome_data(
                status="failure",
                error_code="TEXT_LIMIT_EXCEEDED",
                warnings=[make_warning_data()],
            ),
        ],
    )
    def test_json_round_trip(self, data):
        original = ExpectedOutcome.model_validate(data)

        restored = ExpectedOutcome.model_validate_json(
            original.model_dump_json()
        )

        assert restored == original

    def test_original_input_is_not_modified(self):
        data = make_outcome_data(
            status="success_with_warnings",
            warnings=[make_warning_data()],
        )

        original = deepcopy(data)

        ExpectedOutcome.model_validate(data)

        assert data == original

# ============================================================
# PhraseMatchingScope unit tests
# ============================================================


class TestPhraseMatchingScope:
    """Test phrase matching scope contracts."""

    def test_supported_matching_scopes(self):
        assert {
            scope.value
            for scope in PhraseMatchingScope
        } == {
            "substring",
            "whole_phrase",
        }

    @pytest.mark.parametrize(
        "matching_scope",
        ["substring", "whole_phrase"],
    )
    def test_valid_matching_scopes(
        self,
        matching_scope,
    ):
        phrase = RequiredPhrase.model_validate(
            make_phrase_data(
                matching_scope=matching_scope
            )
        )

        assert (
            phrase.matching_scope.value
            == matching_scope
        )

    def test_default_matching_scope(self):
        data = make_phrase_data()

        del data["matching_scope"]

        phrase = RequiredPhrase.model_validate(data)

        assert (
            phrase.matching_scope
            == PhraseMatchingScope.WHOLE_PHRASE
        )

    @pytest.mark.parametrize(
        "matching_mode",
        ["exact", "case_insensitive", "normalized"],
    )
    @pytest.mark.parametrize(
        "matching_scope",
        ["substring", "whole_phrase"],
    )
    def test_matching_mode_scope_combinations(
        self,
        matching_mode,
        matching_scope,
    ):
        phrase = RequiredPhrase.model_validate(
            make_phrase_data(
                matching_mode=matching_mode,
                matching_scope=matching_scope,
            )
        )

        assert (
            phrase.matching_mode.value
            == matching_mode
        )

        assert (
            phrase.matching_scope.value
            == matching_scope
        )
    @pytest.mark.parametrize(
        "matching_scope",
        [
            "",
            "invalid",
            "SUBSTRING",
            "WHOLE_PHRASE",
            "fuzzy",
            None,
            123,
            True,
            [],
            {},
        ],
    )
    def test_rejects_invalid_matching_scopes(
        self,
        matching_scope,
    ):
        with pytest.raises(ValidationError) as exc_info:
            RequiredPhrase.model_validate(
                make_phrase_data(
                    matching_scope=matching_scope
                )
            )

        assert_validation_error(
            exc_info.value,
            location=("matching_scope",),
            error_type="enum",
        )
    def test_matching_scope_is_frozen(self):
        phrase = RequiredPhrase.model_validate(
            make_phrase_data()
        )

        with pytest.raises(ValidationError) as exc_info:
            phrase.matching_scope = (
                PhraseMatchingScope.SUBSTRING
            )

        assert_validation_error(
            exc_info.value,
            location=("matching_scope",),
            error_type="frozen_instance",
        )

    @pytest.mark.parametrize(
        "matching_scope",
        ["substring", "whole_phrase"],
    )
    @pytest.mark.parametrize(
        "matching_mode",
        ["exact", "case_insensitive", "normalized"],
    )
    def test_json_round_trip(
        self,
        matching_scope,
        matching_mode,
    ):
        original = RequiredPhrase.model_validate(
            make_phrase_data(
                matching_scope=matching_scope,
                matching_mode=matching_mode,
            )
        )

        restored = RequiredPhrase.model_validate_json(
            original.model_dump_json()
        )

        assert restored == original

    def test_matching_scope_json_schema(self):
        schema = RequiredPhrase.model_json_schema()

        assert (
            schema["properties"]["matching_scope"]["default"]
            == "whole_phrase"
        )

        assert (
            "matching_scope"
            not in schema.get("required", [])
        )

        assert set(
            schema["$defs"]["PhraseMatchingScope"]["enum"]
        ) == {
            "substring",
            "whole_phrase",
        }
    def test_accepts_distinct_matching_scopes(self):
        data = make_document_data(
            page_texts=("Java Developer",)
        )

        data["required_phrases"] = [
            make_phrase_data(
                text="Java",
                matching_scope="substring",
            ),
            make_phrase_data(
                text="Java",
                matching_scope="whole_phrase",
            ),
        ]

        document = DocumentGroundTruth.model_validate(
            data
        )

        assert document.required_phrase_count == 2

    @pytest.mark.parametrize(
        "matching_scope",
        ["substring", "whole_phrase"],
    )
    def test_rejects_duplicate_matching_scopes(
        self,
        matching_scope,
    ):
        data = make_document_data(
            page_texts=("Java Developer",)
        )

        phrase = make_phrase_data(
            text="Java",
            matching_scope=matching_scope,
        )

        data["required_phrases"] = [
            phrase,
            deepcopy(phrase),
        ]

        with pytest.raises(ValidationError) as exc_info:
            DocumentGroundTruth.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=(),
            error_type="value_error",
        )

    def test_implicit_and_explicit_scope_are_duplicates(
        self,
    ):
        data = make_document_data(
            page_texts=("Java Developer",)
        )

        implicit = make_phrase_data(text="Java")

        del implicit["matching_scope"]

        explicit = make_phrase_data(
            text="Java",
            matching_scope="whole_phrase",
        )

        data["required_phrases"] = [
            implicit,
            explicit,
        ]

        with pytest.raises(ValidationError) as exc_info:
            DocumentGroundTruth.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=(),
            error_type="value_error",
        )
    def test_ground_truth_schema_version(self):
        assert GROUND_TRUTH_SCHEMA_VERSION == "2.0.0"

    def test_default_document_schema_version(self):
        document = DocumentGroundTruth.model_validate(
            make_document_data()
        )

        assert document.schema_version == "2.0.0"

    def test_explicit_document_schema_version(self):
        data = make_document_data()

        data["schema_version"] = "2.0.0"

        document = DocumentGroundTruth.model_validate(
            data
        )

        assert document.schema_version == "2.0.0"

    @pytest.mark.parametrize(
        "schema_version",
        [
            "1.0.0",
            "1.1.0",
            "3.0.0",
            "",
            None,
            2,
        ],
    )
    def test_rejects_unsupported_schema_versions(
        self,
        schema_version,
    ):
        data = make_document_data()

        data["schema_version"] = schema_version

        with pytest.raises(ValidationError) as exc_info:
            DocumentGroundTruth.model_validate(data)

        assert_validation_error(
            exc_info.value,
            location=("schema_version",),
            error_type="literal_error",
        )

    def test_document_serializes_new_schema_version(self):
        document = DocumentGroundTruth.model_validate(
            make_document_data()
        )

        serialized = document.model_dump(mode="json")

        assert serialized["schema_version"] == "2.0.0"


class TestCrossPageMatching:
    """Regression tests for structured page boundaries."""

    @pytest.mark.parametrize("scope", ["whole_phrase", "substring"])
    @pytest.mark.parametrize("mode", ["exact", "case_insensitive", "normalized"])
    def test_cross_page_phrase_is_not_counted(self, scope, mode):
        phrase = RequiredPhrase.model_validate(
            make_phrase_data("Software Engineer", matching_mode=mode, matching_scope=scope)
        )
        assert count_phrase_occurrences_on_pages(("Software", "Engineer"), phrase) == 0
        data = make_document_data(("Software", "Engineer"))
        data["required_phrases"] = [phrase.model_dump()]
        with pytest.raises(ValidationError, match="minimum occurrence count"):
            DocumentGroundTruth.model_validate(data)

    @pytest.mark.parametrize("scope", ["whole_phrase", "substring"])
    def test_paragraph_break_on_same_page_is_not_page_boundary(self, scope):
        phrase = RequiredPhrase.model_validate(
            make_phrase_data("Software Engineer", matching_mode="normalized", matching_scope=scope)
        )
        assert count_phrase_occurrences_on_pages(("Software\n\nEngineer",), phrase) == 1
        data = make_document_data(("Software\n\nEngineer",))
        data["required_phrases"] = [phrase.model_dump()]
        assert DocumentGroundTruth.model_validate(data).required_phrase_count == 1

    def test_document_occurrences_are_summed_across_pages(self):
        data = make_document_data(("Python Python", "", "Python"))
        data["required_phrases"] = [make_phrase_data(min_occurrences=3)]
        assert DocumentGroundTruth.model_validate(data).page_count == 3

    def test_page_specific_phrase_cannot_borrow_occurrences(self):
        data = make_document_data(("Python", "Python Python"))
        data["required_phrases"] = [make_phrase_data(page_number=1, min_occurrences=2)]
        with pytest.raises(ValidationError, match="minimum occurrence count"):
            DocumentGroundTruth.model_validate(data)

    def test_unannotated_document_uses_existing_text_without_guessing_boundaries(self):
        data = make_document_data(("Software\n\nEngineer",))
        data["pages"] = []
        data["required_phrases"] = [make_phrase_data("Software Engineer", matching_mode="normalized")]
        assert DocumentGroundTruth.model_validate(data).required_phrase_count == 1

    def test_no_pages_to_count(self):
        phrase = RequiredPhrase.model_validate(make_phrase_data())
        assert count_phrase_occurrences_on_pages((), phrase) == 0
