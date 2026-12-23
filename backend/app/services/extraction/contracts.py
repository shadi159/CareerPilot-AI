
from dataclasses import dataclass
from typing import Literal


DocumentType = Literal["pdf", "docx"]


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    """Text extracted from a single PDF page."""

    page_number: int
    text: str
    start_offset: int
    end_offset: int

    @property
    def character_count(self) -> int:
        return len(self.text)

    @property
    def has_text(self) -> bool:
        return bool(self.text.strip())


@dataclass(frozen=True, slots=True)
class ExtractionWarning:
    """Safe quality diagnostic tied to an optional PDF page."""

    code: str
    page_number: int | None = None


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    """Structured result of document text extraction."""

    document_type: DocumentType
    text: str
    processing_time_ms: int
    page_count: int | None = None
    pages: tuple[ExtractedPage, ...] = ()
    warnings: tuple[ExtractionWarning, ...] = ()

    @property
    def character_count(self) -> int:
        return len(self.text)

    @property
    def word_count(self) -> int:
        return len(self.text.split())

    @property
    def has_text(self) -> bool:
        return bool(self.text.strip())

    @property
    def empty_page_numbers(self) -> tuple[int, ...]:
        return tuple(
            page.page_number
            for page in self.pages
            if not page.has_text
        )


    def get_page(
        self,
        page_number: int,
    ) -> ExtractedPage | None:
        """Return a page by its one-based page number."""

        for page in self.pages:
            if page.page_number == page_number:
                return page

        return None

    def get_page_for_offset(
        self,
        offset: int,
    ) -> ExtractedPage | None:
        """Return the page containing a character offset."""

        if offset < 0 or offset >= len(self.text):
            return None

        for page in self.pages:
            if page.start_offset <= offset < page.end_offset:
                return page

        return None

    def get_page_for_span(
        self,
        start_offset: int,
        end_offset: int,
    ) -> ExtractedPage | None:
        """Return the page containing an entire text span."""

        if not 0 <= start_offset < end_offset <= len(self.text):
            return None

        page = self.get_page_for_offset(start_offset)

        if page is None:
            return None

        if end_offset > page.end_offset:
            return None

        return page

