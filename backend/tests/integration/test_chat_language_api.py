
import pytest

from test_resumes import create_authenticated_user
from test_matching_geographic_api import matching_catalog


@pytest.mark.parametrize(
    "message,ui_language,expected_text",
    [
        ("Find jobs in Taiwan", "he", "Israeli job market"),
        ("Find jobs in Germany", "he", "Israeli job market"),
        ("חפש משרות בטאיוואן", "en", "בישראל בלבד"),
        ("חפש משרות היברידיות בטייוואן", "en", "בישראל בלבד"),
    ],
)
def test_chat_geographic_response_language(
    client,
    message,
    ui_language,
    expected_text,
):
    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": ui_language,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert expected_text in data["answer"]
    assert data["jobs"] == []
    assert data["matches"] is None


@pytest.mark.parametrize(
    "message,ui_language,expected_text",
    [
        ("Find jobs in Haifa", "he", "Here are jobs"),
        ("חפש משרות בחיפה", "en", "הנה המשרות"),
        ("Find jobs in Tel Aviv", "he", "Here are jobs"),
        ("חפש משרות בתל אביב", "en", "הנה המשרות"),
    ],
)
def test_chat_job_response_language(
    client,
    matching_catalog,
    message,
    ui_language,
    expected_text,
):
    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": ui_language,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert expected_text in data["answer"]
    assert data["jobs"]


@pytest.mark.parametrize(
    "message,ui_language,expected_text",
    [
        ("Hello", "he", "I can search jobs"),
        ("שלום", "en", "אפשר לחפש משרות"),
        ("Python", "he", "אפשר לחפש משרות"),
        ("Python", "en", "I can search jobs"),
        ("12345", "he", "אפשר לחפש משרות"),
        ("12345", "en", "I can search jobs"),
    ],
)
def test_chat_help_and_language_fallback(
    client,
    message,
    ui_language,
    expected_text,
):
    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": ui_language,
        },
    )

    assert response.status_code == 200
    assert expected_text in response.json()["answer"]


@pytest.mark.parametrize(
    "message,ui_language,expected_text",
    [
        ("Find Python courses", "he", "Here are learning resources"),
        ("חפש קורסים של Python", "en", "הנה מקורות לימוד"),
    ],
)
def test_chat_course_response_language(
    client,
    message,
    ui_language,
    expected_text,
):
    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": ui_language,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert expected_text in data["answer"]
    assert data["courses"]
