
"""Deterministic geographic intent detection for job requests."""

import re
from dataclasses import dataclass

from app.jobs.location import (
    ISRAEL_COUNTRY_ALIASES,
    NORTH_CITIES,
    NORTH_DISTRICTS,
    OTHER_ISRAEL_CITIES,
)
from app.ml.rule_based_extractor import extract_skills
from app.services.extraction import ExtractionResult


@dataclass(frozen=True)
class GeographicIntent:
    location: str | None = None
    region: str | None = None
    unsupported: bool = False


ISRAEL_ALIASES = {
    alias.casefold()
    for alias in ISRAEL_COUNTRY_ALIASES
}

NORTH_ALIASES = {
    alias.casefold()
    for alias in NORTH_DISTRICTS
} | {
    "north",
    "northern israel",
    "north israel",
    "the north",
    "צפון",
    "הצפון",
    "צפון הארץ",
    "אזור הצפון",
}

CITY_ALIASES = {
    alias.casefold(): alias
    for alias in NORTH_CITIES + OTHER_ISRAEL_CITIES
}

CITY_ALIASES.update({
    "חיפה": "Haifa",
    "תל אביב": "Tel Aviv",
    "תל-אביב": "Tel Aviv",
    "ירושלים": "Jerusalem",
})


def _normalize(value: str) -> str:
    """Normalize whitespace and surrounding punctuation."""

    return re.sub(
        r"\s+",
        " ",
        value.casefold(),
    ).strip(" .?!,;")


def _is_skill(value: str) -> bool:
    """Recognize an exact skill rather than a location."""

    skills = extract_skills(
        ExtractionResult("docx", value, 0),
        (),
    )

    return any(
        value == _normalize(skill.name)
        or value == _normalize(skill.normalized_name)
        for skill in skills
    )


def detect_geography(message: str) -> GeographicIntent:
    """Recognize explicit locations in Hebrew and English."""

    value = _normalize(message)

    patterns = (
        r"\b(?:jobs?|roles?|positions?)\s+(?:in|near)\s+(.+)",
        r"(?:משרות|משרה|עבודה)"
        r"(?:\s+(?:היברידיות|היברידית|מרחוק|מהבית|מתאימות|רלוונטיות))*"
        r"\s+ב(?:אזור\s+)?(.+)",
    )

    for pattern in patterns:
        match = re.search(pattern, value)

        if not match:
            continue

        target = _normalize(match.group(1))

        target = re.split(
            r"\s+(?:with|for|posted|that|עם|עבור)\s+",
            target,
            maxsplit=1,
        )[0]

        target = _normalize(target)

        # A skill is not a geographic location.
        if _is_skill(target):
            return GeographicIntent()

        # Inspect all requested locations.
        parts = [
            _normalize(part)
            for part in re.split(
                r"[,;/|]|\s+(?:and|or|או)\s+",
                target,
            )
            if _normalize(part)
        ]

        locations = set()
        regions = set()

        for part in parts:
            if part in ISRAEL_ALIASES:
                continue

            if part in NORTH_ALIASES:
                regions.add("north_israel")
                continue

            if part in CITY_ALIASES:
                locations.add(CITY_ALIASES[part])
                continue

            # Unknown or unsupported location.
            return GeographicIntent(unsupported=True)

        # The current search API accepts one city.
        # Do not silently discard additional cities.
        if len(locations) > 1:
            return GeographicIntent(unsupported=True)

        location = next(iter(locations), None)
        region = next(iter(regions), None)

        return GeographicIntent(
            location=location,
            region=region,
        )

    return GeographicIntent()
