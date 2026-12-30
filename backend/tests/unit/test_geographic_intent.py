
"""Unit tests for bilingual geographic intent detection."""

import pytest

from app.agents.geography import detect_geography


@pytest.mark.parametrize(
    "message,location,region,unsupported",
    [
        ("Find jobs", None, None, False),
        ("Find jobs in Israel", None, None, False),
        ("Find jobs in north", None, "north_israel", False),
        ("Find jobs in Northern Israel", None, "north_israel", False),
        ("Find jobs in Haifa", "Haifa", None, False),
        ("Find jobs in Tel Aviv", "Tel Aviv", None, False),
        ("Find jobs in Taiwan", None, None, True),
        ("Find jobs in Germany", None, None, True),
        ("Find jobs in London", None, None, True),
        ("Find relevant jobs in Taiwan", None, None, True),
        ("Find remote jobs", None, None, False),
        ("Find Python courses", None, None, False),
        ("Find jobs in Haifa with Python", "Haifa", None, False),
        ("חפש משרות בישראל", None, None, False),
        ("חפש משרות בצפון", None, "north_israel", False),
        ("חפש משרות בחיפה", "Haifa", None, False),
        ("חפש משרות בתל אביב", "Tel Aviv", None, False),
        ("חפש משרות בטייוואן", None, None, True),
        ("חפש משרות בגרמניה", None, None, True),
    ],
)
def test_geographic_intent(
    message,
    location,
    region,
    unsupported,
):
    result = detect_geography(message)

    assert result.location == location
    assert result.region == region
    assert result.unsupported == unsupported

@pytest.mark.parametrize(
    "message,location,region,unsupported",
    [
        ("Find jobs in HAI FA", None, None, True),
        ("Find jobs in HAIFA", "Haifa", None, False),
        ("Find jobs in Haifa, Israel", "Haifa", None, False),
        ("Find jobs in Tel Aviv, Israel", "Tel Aviv", None, False),
        ("Find jobs in Taiwan with Python", None, None, True),
        ("Find jobs in Taiwan and Germany", None, None, True),
        ("Find jobs in Haifa and Taiwan", None, None, True),
        ("Find jobs in Python", None, None, False),
        ("Find jobs in the north", None, "north_israel", False),
        ("חפש משרות באזור הצפון", None, "north_israel", False),
        ("חפש משרות בחיפה עם Python", "Haifa", None, False),
        ("חפש משרות היברידיות בטייוואן", None, None, True),
        ("חפש משרות בטאיוואן", None, None, True),
    ],
)
def test_geographic_intent_edge_cases(
    message,
    location,
    region,
    unsupported,
):
    result = detect_geography(message)

    assert (
        result.location,
        result.region,
        result.unsupported,
    ) == (
        location,
        region,
        unsupported,
    )
