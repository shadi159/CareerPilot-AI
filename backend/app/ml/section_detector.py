"""Detect recognized resume headings and original-text section boundaries."""
from dataclasses import dataclass
import unicodedata


@dataclass(frozen=True, slots=True)
class Section:
    type: str
    original_heading: str | None
    start_offset: int
    end_offset: int
    content_start_offset: int


_HEADINGS = {
    "personal_information": ("personal information", "contact", "contact information", "פרטים אישיים", "פרטי קשר"),
    "professional_summary": ("profile", "summary", "about me", "professional summary", "תקציר", "פרופיל", "אודות"),
    "skills": ("skills", "technical skills", "technologies", "tech stack", "כישורים", "כישורים טכנולוגיים", "מיומנויות", "מיומנויות טכניות"),
    "education": ("education", "academic background", "השכלה", "השכלה אקדמית"),
    "experience": ("experience", "work experience", "professional experience", "employment history", "ניסיון", "נסיון", "ניסיון תעסוקתי", "ניסיון מקצועי"),
    "projects": ("projects", "personal projects", "academic projects", "פרויקטים", "פרוייקטים", "פרויקטים אישיים"),
    "languages": ("languages", "language skills", "שפות"),
    "certifications": ("certifications", "certificates", "training", "courses", "relevant courses", "הסמכות", "קורסים", "הכשרות"),
    "volunteering": ("volunteering", "volunteer experience", "התנדבות", "פעילות התנדבותית"),
}
_ALIAS = {heading: kind for kind, headings in _HEADINGS.items() for heading in headings}


def _heading_key(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().strip().split())


def detect_sections(text: str) -> tuple[Section, ...]:
    """The sections cover the original text, including repeated headings."""
    current = ("header", None, 0, 0)
    sections = []
    line_start = 0
    for raw in text.splitlines(keepends=True):
        stripped = raw.strip()
        label, colon, remainder = stripped.partition(":")
        key = _heading_key(label if colon else stripped)
        kind = _ALIAS.get(key)
        # Inline project fields are content, not a new top-level skill section.
        if current[0]=="projects" and colon and remainder.strip() and key in {"technologies","tech stack","טכנולוגיות"}:
            kind=None
        if kind:
            if line_start > current[2]:
                sections.append(Section(current[0],current[1],current[2],line_start,current[3]))
            heading = label.strip() if colon else stripped
            content_start = line_start + len(raw)
            if colon and remainder.strip():
                colon_index = raw.index(":")
                suffix=raw[colon_index+1:]
                content_start = line_start+colon_index+1+len(suffix)-len(suffix.lstrip())
            current=(kind,heading,line_start,content_start)
        line_start+=len(raw)
    if len(text)>current[2]:
        sections.append(Section(current[0],current[1],current[2],len(text),min(current[3],len(text))))
    return tuple(sections)


def section_for_span(sections, start: int, end: int) -> str | None:
    for section in sections:
        if section.start_offset <= start < end <= section.end_offset:
            return section.type
    return None
