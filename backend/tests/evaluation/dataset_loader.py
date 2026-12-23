"""Strict loading of local PDF evaluation datasets, without leaking private data."""
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.constants import MAX_FILE_SIZE
from .metadata_schema import DatasetMetadata, DatasetSplit, DocumentId, SourceGroupId
from .ground_truth_schema import DocumentGroundTruth

MAX_ANNOTATION_BYTES = 2 * 1024 * 1024


class ManifestEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    document_id: DocumentId
    source_group_id: SourceGroupId
    split: DatasetSplit
    path: str

    @model_validator(mode="after")
    def validate_path(self) -> Self:
        if self.path != f"{self.split.value}/{self.document_id}":
            raise ValueError("Manifest path must identify the document within its split.")
        return self


class DatasetManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    dataset_name: str = Field(min_length=1, max_length=150)
    dataset_version: Literal["1.0.0"]
    schema_version: Literal["1.0.0"]
    documents: tuple[ManifestEntry, ...]

    @model_validator(mode="after")
    def check_isolation(self) -> Self:
        ids: set[str] = set()
        groups: dict[str, DatasetSplit] = {}
        for entry in self.documents:
            if entry.document_id in ids:
                raise ValueError("Duplicate document ID.")
            ids.add(entry.document_id)
            if groups.setdefault(entry.source_group_id, entry.split) != entry.split:
                raise ValueError("A source group cannot span dataset splits.")
        return self


@dataclass(frozen=True, slots=True)
class DatasetCase:
    metadata: DatasetMetadata
    ground_truth: DocumentGroundTruth
    pdf_bytes: bytes


def _safe_file(root: Path, relative: Path, limit: int) -> bytes:
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("Dataset path escapes its root or is not a file.")
    with path.open("rb") as handle:
        content = handle.read(limit + 1)
    if len(content) > limit:
        raise ValueError("Dataset file exceeds supported size.")
    return content


def _explicit_schema(content: bytes, model: type[BaseModel]):
    # Explicit versions are required for persisted annotations, even though
    # construction of an in-memory model supports a default version.
    import json
    value = json.loads(content)
    if not isinstance(value, dict) or "schema_version" not in value:
        raise ValueError("Dataset annotation requires an explicit schema_version.")
    return model.model_validate(value)


def load_dataset(root: Path, split: DatasetSplit | None = None) -> tuple[DatasetCase, ...]:
    """Load only the selected split; do not open held-out PDFs during development."""
    root = root.resolve(strict=True)
    manifest = DatasetManifest.model_validate_json(
        _safe_file(root, Path("manifest.json"), MAX_ANNOTATION_BYTES)
    )
    cases: list[DatasetCase] = []
    for entry in manifest.documents:
        if split is not None and entry.split != split:
            continue
        base = Path(entry.path)
        metadata = _explicit_schema(
            _safe_file(root, base / "metadata.json", MAX_ANNOTATION_BYTES), DatasetMetadata
        )
        truth = _explicit_schema(
            _safe_file(root, base / "ground_truth.json", MAX_ANNOTATION_BYTES), DocumentGroundTruth
        )
        if (metadata.document_id, metadata.source_group_id, metadata.split) != (
            entry.document_id, entry.source_group_id, entry.split
        ) or truth.document_id != entry.document_id:
            raise ValueError("Manifest and annotations disagree.")
        if truth.pages and metadata.page_count is not None and truth.page_count != metadata.page_count:
            raise ValueError("Annotated and metadata page counts disagree.")
        if metadata.page_count and metadata.page_count > 1 and not truth.pages and any(
            p.page_number is None for p in truth.required_phrases
        ):
            raise ValueError("Document-level phrases in multi-page PDFs require page annotations.")
        for warning in truth.expected_outcome.warnings:
            if metadata.page_count is not None and warning.page_number and warning.page_number > metadata.page_count:
                raise ValueError("Warning refers to an unknown page.")
        cases.append(DatasetCase(metadata, truth, _safe_file(root, base / "document.pdf", MAX_FILE_SIZE)))
    return tuple(cases)
