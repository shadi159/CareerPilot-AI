
"""Integration tests for Israeli job location filtering."""

import pytest
from sqlalchemy import select

from app.jobs.discovery import Board, Posting
from app.jobs.repository import refresh
from app.jobs.location import geographic_filter
from app.models.job import Job


LOCATION_CASES = [
    # Israeli northern locations
    ("Haifa", True, True),
    ("Haifa District, Israel", True, True),
    ("Yokneam", True, True),
    ("Yoqneam", True, True),
    ("Nazareth", True, True),
    ("Kiryat Shmona", True, True),
    ("Karmiel", True, True),
    ("Tiberias", True, True),
    ("חיפה", True, True),
    ("יקנעם", True, True),
    ("קריית שמונה", True, True),
    ("מחוז הצפון, ישראל", True, True),
    ("Northern District, Israel", True, True),

    # Other Israeli locations
    ("Israel", True, False),
    ("ישראל", True, False),
    ("إسرائيل", True, False),
    ("Tel Aviv", True, False),
    ("Tel Aviv ", True, False),
    ("Tel Aviv-Yafo, Tel Aviv District, Israel", True, False),
    ("Jerusalem", True, False),
    ("Herzliya", True, False),
    ("Beer Sheva", True, False),
    ("Lod", True, False),
    ("תל אביב", True, False),
    ("ירושלים", True, False),
    ("באר שבע", True, False),
    ("Israel - R&D Center", True, False),

    # Foreign locations
    ("Taipei, Taiwan", False, False),
    ("San Jose, California, USA", False, False),
    ("New York, United States", False, False),
    ("Toronto, Canada", False, False),
    ("London, United Kingdom", False, False),
    ("Aachen, Germany", False, False),
    ("Paris, France", False, False),
    ("Nazareth, Pennsylvania, USA", False, False),
    ("Acre, Brazil", False, False),

    # Remote locations
    ("Remote - Israel", True, False),
    ("Remote - Haifa, Israel", True, True),
    ("Remote - USA", False, False),
    ("Remote - Canada", False, False),
    ("Remote", False, False),
    ("Worldwide", False, False),

    # Unknown or ambiguous locations
    ("Unknown", False, False),
    ("Multiple Locations", False, False),
    ("North District", False, False),
    ("Northern District", False, False),
    ("EMEA", False, False),
    ("N/A", False, False),

    # Case and boundary handling
    ("HAIFA", True, True),
    ("haifa", True, True),
    ("  Tel Aviv  ", True, False),
    ("ISRAEL", True, False),
    ("NotIsrael", False, False),
    ("Israelville", False, False),
    ("HaifaTown", False, False),


    # Multiple geographic locations
    ("Haifa, Israel; New York, USA", True, True),
    ("New York, USA; Haifa, Israel", True, True),
    ("Tel Aviv, Israel; London, UK", True, False),
    ("Taipei, Taiwan; Toronto, Canada", False, False),
    ("Tel Aviv, Israel; Nazareth, Pennsylvania, USA", True, False),
    ("Acre, Brazil; Tel Aviv, Israel", True, False),
    ("Northern District, Canada; Tel Aviv, Israel", True, False),
    ("Haifa, Israel / London, UK", True, True),
    ("London, UK / Haifa, Israel", True, True),
    ("Tel Aviv, Israel / Acre, Brazil", True, False),
    ("Remote - Israel; Remote - USA", True, False),
    ("Remote - USA; Remote - Haifa, Israel", True, True),

    # Additional formatting cases
    ("(Israel)", True, False),
    ("Remote — Israel", True, False),
    ("Remote – Haifa, Israel", True, True),
    ("Remote (Israel)", True, False),
    ("Remote (USA)", False, False),
    ("   ", False, False),

]


@pytest.mark.parametrize(
    "location,expected_israel,expected_north",
    LOCATION_CASES,
)
def test_geographic_location(
    db_session,
    location,
    expected_israel,
    expected_north,
):
    board = Board(
        provider="ashby",
        slug="geographic-location-test",
        company="Synthetic",
    )

    posting = Posting(
        external_id="location-test",
        title="Python Developer",
        location=location,
        description="Python",
        url="https://example.com/jobs/location-test",
    )

    refresh(db_session, board, [posting])

    israel_jobs = db_session.scalars(
        select(Job).where(
            Job.active.is_(True),
            geographic_filter(),
        )
    ).all()

    north_jobs = db_session.scalars(
        select(Job).where(
            Job.active.is_(True),
            geographic_filter("north_israel"),
        )
    ).all()

    assert bool(israel_jobs) == expected_israel, (
        f"Incorrect Israel classification: {location!r}"
    )

    assert bool(north_jobs) == expected_north, (
        f"Incorrect North Israel classification: {location!r}"
    )
