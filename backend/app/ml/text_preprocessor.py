"""Unicode normalization with reversible evidence spans on immutable source text."""
from dataclasses import dataclass
import unicodedata

import regex


@dataclass(frozen=True, slots=True)
class NormalizedText:
    text: str
    source_spans: tuple[tuple[int, int], ...]

    def original_span(self, start: int, end: int) -> tuple[int, int]:
        """Translate a non-empty half-open normalized span to original offsets."""
        if not 0 <= start < end <= len(self.text):
            raise ValueError("Invalid normalized evidence span.")
        return self.source_spans[start][0], self.source_spans[end-1][1]


def normalize_text(text: str, *, source_offset: int = 0) -> NormalizedText:
    """Normalize one logical text unit (never join PDF pages before matching).

    NFKC and Unicode casefold are applied by grapheme cluster. Repeated
    whitespace is collapsed and edge whitespace removed. Original text and
    half-open offsets remain unchanged and no diacritics are stripped.
    """
    if source_offset < 0:
        raise ValueError("Source offset must be non-negative.")
    chars = []
    spans = []
    for match in regex.finditer(r"\X", text):
        start, end = match.span()
        start += source_offset
        end += source_offset
        for c in unicodedata.normalize("NFKC", match.group()).casefold():
            if c.isspace():
                if chars and chars[-1] == " ":
                    spans[-1] = (spans[-1][0], end)
                elif chars:
                    chars.append(" ")
                    spans.append((start, end))
            elif unicodedata.category(c) not in {"Cc", "Cf"}:
                chars.append(c)
                spans.append((start, end))
    if chars and chars[-1] == " ":
        chars.pop()
        spans.pop()
    return NormalizedText("".join(chars), tuple(spans))
