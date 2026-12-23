"""Conservative reading-order reconstruction and observable PDF quality warnings.

PDFs do not necessarily encode a logical reading order. Reconstruct only
well-separated columns; otherwise retain the native extraction and flag
ambiguity rather than guessing text or reversing entire Unicode runs.
"""
from dataclasses import dataclass
import unicodedata


@dataclass(frozen=True, slots=True)
class TextBlock:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str


def _rtl_dominant(text: str) -> bool:
    rtl = sum(unicodedata.bidirectional(c) in {"R", "AL"} for c in text)
    ltr = sum(unicodedata.bidirectional(c) == "L" for c in text)
    return rtl > ltr


def reconstruct_columns(blocks: list[TextBlock], width: float) -> tuple[str | None, tuple[str, ...]]:
    """Return a confidently separated two-column reading order, or no override.

    A large central horizontal gutter and overlapping vertical ranges are
    required, and full-width text cannot intersect the column body.
    """
    if width <= 0 or len(blocks) < 4:
        return None, ()
    middle = width / 2
    left = [b for b in blocks if b.x1 <= middle]
    right = [b for b in blocks if b.x0 >= middle]
    if len(left) < 2 or len(right) < 2:
        return None, ()
    gutter = min(b.x0 for b in right) - max(b.x1 for b in left)
    body_top = max(min(b.y0 for b in left), min(b.y0 for b in right))
    body_bottom = min(max(b.y1 for b in left), max(b.y1 for b in right))
    if gutter < width * 0.04 or body_bottom <= body_top:
        return None, ()
    crossing = [b for b in blocks if b not in left and b not in right]
    if any(b.y0 < body_bottom and b.y1 > body_top for b in crossing):
        return None, ("complex_layout", "ambiguous_reading_order")
    top = sorted((b for b in crossing if b.y1 <= body_top), key=lambda b: b.y0)
    bottom = sorted((b for b in crossing if b.y0 >= body_bottom), key=lambda b: b.y0)
    if len(top) + len(bottom) != len(crossing):
        return None, ("complex_layout", "ambiguous_reading_order")
    left.sort(key=lambda b: (b.y0, b.x0))
    right.sort(key=lambda b: (b.y0, b.x0))
    cols = right + left if _rtl_dominant(" ".join(b.text for b in blocks)) else left + right
    return "\n".join(b.text.strip() for b in top + cols + bottom), ("complex_layout",)


def text_quality_warnings(text: str) -> tuple[str, ...]:
    """Only report issues directly observable in extracted text."""
    if not text.strip():
        return ("empty_page",)
    warnings = []
    if "\ufffd" in text:
        warnings.append("replacement_characters")
        warnings.append("suspected_encoding_issue")
    if any(unicodedata.category(c) == "Co" for c in text):
        warnings.append("suspected_missing_text")
    if not any(c.isalpha() or c.isnumeric() for c in text):
        warnings.append("low_text_density")
    return tuple(warnings)
