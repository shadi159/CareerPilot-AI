
"""Shared geographic filtering for the Israeli job market."""

import re

from sqlalchemy import and_, func, or_, select

from app.models.job import Job


ISRAEL_COUNTRY_ALIASES = (
    "Israel",
    "ישראל",
    "إسرائيل",
)

NORTH_CITIES = (
    "Haifa", "Yokneam", "Yoqneam", "Yokneam Illit",
    "Nazareth", "Nof Hagalil", "Galilee", "Golan",
    "Kiryat Shmona", "Qiryat Shemona", "Tel Hai",
    "Karmiel", "Acre", "Akko", "Nahariya",
    "Tiberias", "Afula", "Migdal Haemek",
    "Safed", "Tzfat", "Rosh Pina", "Katzrin",
    "חיפה", "יקנעם", "יוקנעם", "נצרת",
    "נוף הגליל", "גליל", "גולן",
    "קריית שמונה", "קרית שמונה", "תל חי",
    "כרמיאל", "עכו", "נהריה", "טבריה",
    "עפולה", "מגדל העמק", "צפת",
    "ראש פינה", "קצרין",
)

NORTH_DISTRICTS = (
    "Haifa District",
    "North District",
    "Northern District",
    "מחוז חיפה",
    "מחוז הצפון",
)

OTHER_ISRAEL_CITIES = (
    "Tel Aviv", "Tel Aviv-Yafo", "Tel Aviv District",
    "Jerusalem", "Herzliya", "Raanana",
    "Ra'anana", "Petah Tikva", "Petach Tikva",
    "Ramat Gan", "Netanya", "Rehovot",
    "Rishon LeZion", "Beer Sheva", "Be'er Sheva",
    "Ashdod", "Ashkelon", "Holon", "Bat Yam",
    "Kfar Saba", "Hod Hasharon", "Modiin",
    "Lod", "Ramla", "Eilat",
    "תל אביב", "תל אביב-יפו", "ירושלים",
    "הרצליה", "רעננה", "פתח תקווה",
    "רמת גן", "נתניה", "רחובות",
    "ראשון לציון", "באר שבע", "אשדוד",
    "אשקלון", "חולון", "בת ים",
    "כפר סבא", "הוד השרון", "מודיעין",
    "לוד", "רמלה", "אילת",
)



def _location_pattern(aliases: tuple[str, ...]) -> str:
    """Match complete aliases rather than arbitrary substrings."""
    alternatives = "|".join(
        re.escape(alias) for alias in aliases
    )

    return (
        rf"(^|[[:space:],;/()–—-])"
        rf"({alternatives})"
        rf"($|[[:space:],;/()–—-])"
    )


def _exact_location(location, aliases: tuple[str, ...]):
    """Match standalone locality names."""
    return func.lower(func.trim(location)).in_(
        tuple(alias.lower() for alias in aliases)
    )


def _location_parts():
    """Split a multi-location posting into separate locations."""
    return (
        func.regexp_split_to_table(
            Job.location,
            r"[;/|]+",
        )
        .table_valued("location_part")
        .render_derived()
        .alias("location_parts")
    )


def _israel_part_filter(location):
    """Require Israeli evidence within one location."""
    country = location.regexp_match(
        _location_pattern(ISRAEL_COUNTRY_ALIASES),
        flags="i",
    )

    standalone_city = _exact_location(
        location,
        NORTH_CITIES + OTHER_ISRAEL_CITIES,
    )

    return or_(country, standalone_city)


def israel_location_filter():
    """Require at least one Israeli location."""
    parts = _location_parts()
    location = parts.c.location_part

    return (
        select(1)
        .select_from(parts)
        .where(_israel_part_filter(location))
        .correlate(Job)
        .exists()
    )


def north_israel_location_filter():
    """Require Israeli and northern evidence in the same location."""
    parts = _location_parts()
    location = parts.c.location_part

    northern_location = location.regexp_match(
        _location_pattern(NORTH_CITIES + NORTH_DISTRICTS),
        flags="i",
    )

    return (
        select(1)
        .select_from(parts)
        .where(
            and_(
                _israel_part_filter(location),
                northern_location,
            )
        )
        .correlate(Job)
        .exists()
    )


def geographic_filter(region: str | None = None):
    """Return the geographic predicate for job queries."""
    if region == "north_israel":
        return north_israel_location_filter()

    return israel_location_filter()
