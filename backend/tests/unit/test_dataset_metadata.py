
"""Unit tests for PDF dataset metadata contracts."""

import json
from enum import StrEnum

import pytest
from pydantic import ValidationError

from app.core.constants import MAX_PDF_PAGES

from evaluation.metadata_schema import (
    DatasetMetadata,
    DatasetSplit,
    DatasetCategory,
    DocumentLanguage,
    TextDirection,
    DocumentLayout,
    MAX_FONT_FAMILIES,
    MAX_FONT_STYLES,
)


@pytest.fixture
def valid_data() -> dict:
    """Return fresh synthetic metadata for each test."""

    return {
        "document_id": "pdf_0001",
        "source_group_id": "cv_template_001",
        "synthetic": True,
        "split": "development",
        "categories": ["language", "fonts"],
        "producer": "Microsoft Word",
        "font_families": ["Arial", "Noto Sans Hebrew"],
        "font_styles": ["Regular", "Bold"],
        "language": "mixed",
        "base_direction": "rtl",
        "layout": "single_column",
        "page_count": 1,
    }


class TestDatasetEnums:
    """Verify enum contracts."""

    @pytest.mark.parametrize(
        "enum_class, expected_count",
        [
            (DatasetSplit, 3),
            (DatasetCategory, 6),
            (DocumentLanguage, 4),
            (TextDirection, 4),
            (DocumentLayout, 15),
        ],
    )
    def test_enum_contract(self, enum_class, expected_count):

        values = [member.value for member in enum_class]

        assert issubclass(enum_class, StrEnum)
        assert len(values) == expected_count
        assert len(enum_class.__members__) == len(set(values))
        assert all(isinstance(member, str) for member in enum_class)
        assert json.loads(json.dumps(list(enum_class))) == values

        for member in enum_class:
            assert enum_class(member.value) is member

        with pytest.raises(ValueError):
            enum_class("__invalid_value__")


class TestDatasetMetadata:
    """Verify valid metadata construction."""

    def test_valid_metadata(self, valid_data):

        metadata = DatasetMetadata.model_validate(valid_data)

        assert metadata.document_id == "pdf_0001"
        assert metadata.source_group_id == "cv_template_001"
        assert metadata.synthetic is True
        assert metadata.schema_version == "1.0.0"
        assert metadata.redistribution_approved is False
        assert metadata.split is DatasetSplit.DEVELOPMENT

        assert metadata.categories == (
            DatasetCategory.LANGUAGE,
            DatasetCategory.FONTS,
        )

        assert metadata.language is DocumentLanguage.MIXED
        assert metadata.base_direction is TextDirection.RTL
        assert metadata.layout is DocumentLayout.SINGLE_COLUMN
        assert metadata.page_count == 1
        assert len(DatasetMetadata.model_fields) == 14

    @pytest.mark.parametrize(
        "changes",
        [
            {"font_families": []},
            {"font_styles": []},
            {"font_families": ["גופן עברי"]},
            {"font_families": ["Future Custom Font"]},
            {"producer": "Future PDF Generator"},
            {"font_families": ["Arial", "Arial Narrow"]},
            {"page_count": MAX_PDF_PAGES},
            {"page_count": MAX_PDF_PAGES + 1},
            {"page_count": 1000},
            {"page_count": None},
            {"source_group_id": "a" * 100},
            {"producer": "a" * 150},
            {"categories": list(DatasetCategory)},
            {
                "font_families": [
                    f"Font {i}" for i in range(MAX_FONT_FAMILIES)
                ],
            },
            {
                "font_styles": [
                    f"Style {i}" for i in range(MAX_FONT_STYLES)
                ],
            },
        ],
    )
    def test_valid_variations(self, valid_data, changes):

        metadata = DatasetMetadata.model_validate({
            **valid_data,
            **changes,
        })

        assert isinstance(metadata, DatasetMetadata)

    def test_empty_font_collections(self, valid_data):

        metadata = DatasetMetadata.model_validate({
            **valid_data,
            "font_families": [],
            "font_styles": [],
        })

        assert metadata.font_families == ()
        assert metadata.font_styles == ()

    def test_whitespace_stripping(self, valid_data):

        metadata = DatasetMetadata.model_validate({
            **valid_data,
            "producer": " Microsoft Word ",
            "font_families": [" Arial "],
            "font_styles": [" Regular "],
        })

        assert metadata.producer == "Microsoft Word"
        assert metadata.font_families == ("Arial",)
        assert metadata.font_styles == ("Regular",)


class TestFieldValidation:
    """Verify rejection of invalid field values."""

    @pytest.mark.parametrize(
        "field, value",
        [
            ("document_id", "invalid"),
            ("document_id", "pdf_001"),
            ("document_id", "pdf_00001"),
            ("document_id", "pdf_abcd"),
            ("document_id", 1),
            ("schema_version", "2.0.0"),
            ("source_group_id", "../private"),
            ("source_group_id", ""),
            ("source_group_id", "a" * 101),
            ("source_group_id", "group with spaces"),
            ("synthetic", "true"),
            ("synthetic", 1),
            ("split", "training"),
            ("categories", []),
            ("categories", ["invalid"]),
            ("categories", ["fonts"] * 7),
            ("producer", "   "),
            ("producer", "a" * 151),
            ("producer", 123),
            ("font_families", [""]),
            ("font_families", [123]),
            ("font_families", ["a" * 151]),
            (
                "font_families",
                [
                    f"Font {i}"
                    for i in range(MAX_FONT_FAMILIES + 1)
                ],
            ),
            ("font_styles", [" "]),
            ("font_styles", [123]),
            (
                "font_styles",
                [
                    f"Style {i}"
                    for i in range(MAX_FONT_STYLES + 1)
                ],
            ),
            ("language", "invalid"),
            ("base_direction", "invalid"),
            ("layout", "invalid"),
            ("page_count", 0),
            ("page_count", -1),
            ("page_count", "1"),
            ("page_count", 1.0),
            ("page_count", True),
            ("redistribution_approved", 1),
            ("redistribution_approved", "true"),
        ],
    )
    def test_invalid_field(self, valid_data, field, value):

        with pytest.raises(ValidationError) as error:

            DatasetMetadata.model_validate({
                **valid_data,
                field: value,
            })

        assert any(
            item["loc"][0] == field
            for item in error.value.errors()
        )

    @pytest.mark.parametrize(
        "field",
        [
            "document_id",
            "source_group_id",
            "synthetic",
            "split",
            "categories",
            "producer",
            "font_families",
            "font_styles",
            "language",
            "base_direction",
            "layout",
            "page_count",
        ],
    )
    def test_missing_required_field(self, valid_data, field):

        valid_data.pop(field)

        with pytest.raises(ValidationError) as error:
            DatasetMetadata.model_validate(valid_data)

        assert any(
            item["loc"] == (field,)
            and item["type"] == "missing"
            for item in error.value.errors()
        )

    def test_unknown_field_rejected(self, valid_data):

        with pytest.raises(ValidationError) as error:

            DatasetMetadata.model_validate({
                **valid_data,
                "unexpected_field": "value",
            })

        assert error.value.errors()[0]["type"] == "extra_forbidden"

    @pytest.mark.parametrize(
        "field, value",
        [
            ("producer", "Microsoft\x00Word"),
            ("producer", "Microsoft\nWord"),
            ("producer", "Microsoft\tWord"),
            ("font_families", ["Arial\x00MT"]),
            ("font_styles", ["Reg\tular"]),
            ("font_styles", ["Reg\nular"]),
        ],
    )
    def test_control_characters_rejected(
        self, valid_data, field, value
    ):

        with pytest.raises(
            ValidationError,
            match="control characters",
        ):
            DatasetMetadata.model_validate({
                **valid_data,
                field: value,
            })


class TestDuplicateDetection:
    """Verify duplicate rejection and Unicode comparison."""

    def test_duplicate_categories(self, valid_data):

        with pytest.raises(
            ValidationError,
            match="categories must be unique",
        ):
            DatasetMetadata.model_validate({
                **valid_data,
                "categories": ["fonts", "fonts"],
            })

    @pytest.mark.parametrize(
        "field, values",
        [
            ("font_families", ["Arial", "Arial"]),
            ("font_families", ["Arial", "arial"]),
            ("font_families", ["Arial", "ARIAL"]),
            ("font_families", ["Arial", " Arial "]),
            ("font_families", ["Caf\u00e9", "Cafe\u0301"]),
            ("font_styles", ["Regular", "Regular"]),
            ("font_styles", ["Bold", "bold"]),
        ],
    )
    def test_duplicate_font_metadata(
        self, valid_data, field, values
    ):

        with pytest.raises(
            ValidationError,
            match="Font metadata entries must be unique",
        ):
            DatasetMetadata.model_validate({
                **valid_data,
                field: values,
            })

    def test_original_font_name_preserved(self, valid_data):

        original_name = "Cafe\u0301"

        metadata = DatasetMetadata.model_validate({
            **valid_data,
            "font_families": [original_name],
        })

        assert metadata.font_families == (original_name,)


class TestRedistributionPolicy:
    """Verify privacy-related metadata rules."""

    @pytest.mark.parametrize(
        "synthetic, approved",
        [
            (True, False),
            (True, True),
            (False, False),
        ],
    )
    def test_allowed_redistribution_states(
        self, valid_data, synthetic, approved
    ):

        metadata = DatasetMetadata.model_validate({
            **valid_data,
            "synthetic": synthetic,
            "redistribution_approved": approved,
        })

        assert metadata.synthetic is synthetic
        assert metadata.redistribution_approved is approved

    def test_non_synthetic_redistribution_rejected(
        self, valid_data
    ):

        with pytest.raises(
            ValidationError,
            match="Only synthetic documents",
        ):
            DatasetMetadata.model_validate({
                **valid_data,
                "synthetic": False,
                "redistribution_approved": True,
            })


class TestImmutability:
    """Verify that validated metadata cannot be mutated normally."""

    @pytest.mark.parametrize(
        "field, value",
        [
            ("page_count", 2),
            ("producer", "Another Producer"),
            ("synthetic", False),
            ("redistribution_approved", True),
            ("categories", (DatasetCategory.FONTS,)),
        ],
    )
    def test_field_reassignment_blocked(
        self, valid_data, field, value
    ):

        metadata = DatasetMetadata.model_validate(valid_data)
        original = getattr(metadata, field)

        with pytest.raises(ValidationError) as error:
            setattr(metadata, field, value)

        assert error.value.errors()[0]["type"] == "frozen_instance"
        assert getattr(metadata, field) == original

    @pytest.mark.parametrize(
        "field",
        [
            "categories",
            "font_families",
            "font_styles",
        ],
    )
    def test_collection_mutation_blocked(self, valid_data, field):

        metadata = DatasetMetadata.model_validate(valid_data)
        collection = getattr(metadata, field)

        assert isinstance(collection, tuple)

        with pytest.raises(AttributeError):
            collection.append("invalid")

    def test_input_mutation_does_not_change_model(self, valid_data):

        metadata = DatasetMetadata.model_validate(valid_data)

        valid_data["font_families"].append("David")
        valid_data["categories"].append("layout")

        assert metadata.font_families == (
            "Arial",
            "Noto Sans Hebrew",
        )

        assert metadata.categories == (
            DatasetCategory.LANGUAGE,
            DatasetCategory.FONTS,
        )


class TestSerialization:
    """Verify JSON interoperability."""

    def test_json_round_trip(self, valid_data):

        metadata = DatasetMetadata.model_validate(valid_data)

        restored = DatasetMetadata.model_validate_json(
            metadata.model_dump_json()
        )

        assert restored == metadata

    def test_json_array_representation(self, valid_data):

        metadata = DatasetMetadata.model_validate(valid_data)
        serialized = json.loads(metadata.model_dump_json())

        assert serialized["categories"] == ["language", "fonts"]

        assert serialized["font_families"] == [
            "Arial",
            "Noto Sans Hebrew",
        ]

        assert serialized["font_styles"] == ["Regular", "Bold"]

    def test_json_schema_generation(self):

        schema = DatasetMetadata.model_json_schema()

        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False
        assert len(schema["properties"]) == 14

    def test_invalid_json_rejected(self):

        with pytest.raises(ValidationError):
            DatasetMetadata.model_validate_json("{invalid json")

    def test_json_privacy_policy_enforced(self, valid_data):

        invalid_json = json.dumps({
            **valid_data,
            "synthetic": False,
            "redistribution_approved": True,
        })

        with pytest.raises(
            ValidationError,
            match="Only synthetic documents",
        ):
            DatasetMetadata.model_validate_json(invalid_json)


class TestPageCountCompatibility:
    """Verify metadata support for negative extraction cases."""

    @pytest.mark.parametrize(
        "page_count",
        [
            1,
            50,
            51,
            100,
            1000,
            None,
        ],
    )
    def test_supported_page_counts(
        self,
        valid_data,
        page_count,
    ):
        metadata = DatasetMetadata.model_validate({
            **valid_data,
            "page_count": page_count,
        })

        assert metadata.page_count == page_count

    @pytest.mark.parametrize(
        "page_count",
        [
            0,
            -1,
            -100,
            "51",
            51.0,
            True,
            False,
        ],
    )
    def test_invalid_page_counts(
        self,
        valid_data,
        page_count,
    ):
        with pytest.raises(ValidationError):
            DatasetMetadata.model_validate({
                **valid_data,
                "page_count": page_count,
            })

    def test_page_count_remains_required(self, valid_data):
        data = valid_data.copy()
        data.pop("page_count")

        with pytest.raises(ValidationError) as exc:
            DatasetMetadata.model_validate(data)

        assert any(
            error["loc"] == ("page_count",)
            and error["type"] == "missing"
            for error in exc.value.errors()
        )

    def test_known_page_count(self, valid_data):
        metadata = DatasetMetadata.model_validate({
            **valid_data,
            "page_count": 51,
        })

        assert metadata.has_known_page_count
        assert not metadata.is_page_count_unknown

    def test_unknown_page_count(self, valid_data):
        metadata = DatasetMetadata.model_validate({
            **valid_data,
            "page_count": None,
        })

        assert not metadata.has_known_page_count
        assert metadata.is_page_count_unknown

    def test_unknown_page_count_json(self, valid_data):
        metadata = DatasetMetadata.model_validate({
            **valid_data,
            "page_count": None,
        })

        serialized = json.loads(
            metadata.model_dump_json()
        )

        assert serialized["page_count"] is None

    def test_unknown_page_count_round_trip(self, valid_data):
        metadata = DatasetMetadata.model_validate({
            **valid_data,
            "page_count": None,
        })

        restored = DatasetMetadata.model_validate_json(
            metadata.model_dump_json()
        )

        assert restored == metadata

    def test_computed_properties_excluded(self, valid_data):
        metadata = DatasetMetadata.model_validate(
            valid_data
        )

        serialized = metadata.model_dump()

        assert "has_known_page_count" not in serialized
        assert "is_page_count_unknown" not in serialized
        assert len(serialized) == 14

    def test_production_page_limit_unchanged(self):
        assert MAX_PDF_PAGES == 50

    def test_metadata_schema_field_count(self):
        assert len(DatasetMetadata.model_fields) == 14

    def test_page_count_required_in_json_schema(self):
        schema = DatasetMetadata.model_json_schema()

        assert "page_count" in schema["required"]
