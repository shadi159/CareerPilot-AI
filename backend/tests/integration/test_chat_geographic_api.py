
"""Geographic integration tests for the CareerPilot chatbot."""

import pytest
from sqlalchemy import select

from app.models.job import Job
from test_resumes import create_authenticated_user
from test_matching_geographic_api import (
    reviewed_profile,
    matching_catalog,
)


@pytest.mark.parametrize(
    "message,language",
    [
        ("Find jobs", "en"),
        ("חפש משרות", "he"),
    ],
)
def test_chat_default_israel_only(
    client,
    matching_catalog,
    message,
    language,
):
    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": language,
        },
    )

    assert response.status_code == 200

    jobs = response.json()["jobs"]

    assert {job["location"] for job in jobs} == {
        "Haifa",
        "יקנעם",
        "Tel Aviv",
        "Remote - Israel",
    }


@pytest.mark.parametrize(
    "message,language",
    [
        ("Find jobs in north", "en"),
        ("חפש משרות בצפון", "he"),
    ],
)
def test_chat_north_israel_only(
    client,
    matching_catalog,
    message,
    language,
):
    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": language,
        },
    )

    assert response.status_code == 200

    jobs = response.json()["jobs"]

    assert {job["location"] for job in jobs} == {
        "Haifa",
        "יקנעם",
    }


def test_chat_remote_israel_only(
    client,
    matching_catalog,
):
    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": "Find remote jobs",
            "language": "en",
        },
    )

    assert response.status_code == 200

    jobs = response.json()["jobs"]

    assert len(jobs) == 1
    assert jobs[0]["location"] == "Remote - Israel"


@pytest.mark.parametrize(
    "message,language",
    [
        ("Find relevant jobs", "en"),
        ("Find relevant jobs in north", "en"),
    ],
)
def test_chat_matching_geographic_filter(
    client,
    reviewed_profile,
    matching_catalog,
    message,
    language,
):
    headers, path = reviewed_profile
    analysis_id = path.rsplit("/", 1)[-1]

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "message": message,
            "language": language,
            "analysis_id": analysis_id,
        },
    )

    assert response.status_code == 200

    items = response.json()["matches"]["items"]

    locations = {
        item["job"]["location"]
        for item in items
    }

    if "north" in message:
        assert locations == {"Haifa", "יקנעם"}
    else:
        assert locations == {
            "Haifa",
            "יקנעם",
            "Tel Aviv",
            "Remote - Israel",
        }


@pytest.mark.parametrize(
    "key",
    [
        "taiwan",
        "usa",
        "remote-us",
        "remote-unknown",
        "unknown",
    ],
)
def test_chat_foreign_job_learning_blocked(
    client,
    db_session,
    reviewed_profile,
    matching_catalog,
    key,
):
    headers, path = reviewed_profile
    analysis_id = path.rsplit("/", 1)[-1]

    job = db_session.scalar(
        select(Job).where(
            Job.title == f"Python Developer {key}"
        )
    )

    assert job is not None

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "message": "Find courses",
            "language": "en",
            "analysis_id": analysis_id,
            "job_id": str(job.id),
        },
    )

    assert response.status_code == 404


def test_chat_israeli_job_learning_allowed(
    client,
    db_session,
    reviewed_profile,
    matching_catalog,
):
    headers, path = reviewed_profile
    analysis_id = path.rsplit("/", 1)[-1]

    job = db_session.scalar(
        select(Job).where(
            Job.title == "Python Developer north"
        )
    )

    assert job is not None

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "message": "Find courses",
            "language": "en",
            "analysis_id": analysis_id,
            "job_id": str(job.id),
        },
    )

    assert response.status_code == 200
    assert response.json()["learning"] is not None

@pytest.mark.parametrize(
    "message,language,expected_text",
    [
        ("Find jobs in Taiwan", "en", "Israeli job market"),
        ("Find jobs in Germany", "en", "Israeli job market"),
        ("Find jobs in London", "en", "Israeli job market"),
        ("Find jobs in USA", "en", "Israeli job market"),
        ("Find jobs in Canada", "en", "Israeli job market"),
        ("חפש משרות בטייוואן", "he", "בישראל בלבד"),
        ("חפש משרות בגרמניה", "he", "בישראל בלבד"),
        ("חפש משרות בלונדון", "he", "בישראל בלבד"),
    ],
)
def test_chat_unsupported_location(
    client,
    matching_catalog,
    message,
    language,
    expected_text,
):
    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": language,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert expected_text in data["answer"]
    assert data["jobs"] == []
    assert data["matches"] is None
    assert data["learning"] is None
    assert data["courses"] == []

@pytest.mark.parametrize(
    "message,language,expected_location",
    [
        ("Find jobs in Haifa", "en", "Haifa"),
        ("Find jobs in Tel Aviv", "en", "Tel Aviv"),
        ("חפש משרות בחיפה", "he", "Haifa"),
        ("חפש משרות בתל אביב", "he", "Tel Aviv"),
    ],
)
def test_chat_explicit_israeli_city(
    client,
    matching_catalog,
    message,
    language,
    expected_location,
):
    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": language,
        },
    )

    assert response.status_code == 200

    jobs = response.json()["jobs"]

    assert jobs

    assert all(
        expected_location.casefold() in job["location"].casefold()
        for job in jobs
    )

@pytest.mark.parametrize(
    "message,language,expected_text",
    [
        (
            "Find relevant jobs in Taiwan",
            "en",
            "Israeli job market",
        ),
        (
            "Find relevant jobs in Germany",
            "en",
            "Israeli job market",
        ),
    ],
)
def test_chat_unsupported_location_matching(
    client,
    reviewed_profile,
    matching_catalog,
    message,
    language,
    expected_text,
):
    headers, path = reviewed_profile
    analysis_id = path.rsplit("/", 1)[-1]

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "message": message,
            "language": language,
            "analysis_id": analysis_id,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert expected_text in data["answer"]
    assert data["jobs"] == []
    assert data["matches"] is None

@pytest.mark.parametrize(
    "message,language,expected_text",
    [
        ("Find jobs in Taiwan", "en", "Israeli job market"),
        ("Find jobs in Haifa and Taiwan", "en", "Israeli job market"),
        ("חפש משרות בגרמניה", "he", "בישראל בלבד"),
        ("חפש משרות היברידיות בטייוואן", "he", "בישראל בלבד"),
    ],
)
def test_chat_local_llm_geographic_restriction(
    client,
    matching_catalog,
    monkeypatch,
    message,
    language,
    expected_text,
):
    from app.api import chat as chat_module
    from app.agents.router import Plan

    monkeypatch.setattr(
        chat_module.settings,
        "LOCAL_CHAT_MODEL_ENABLED",
        True,
    )

    monkeypatch.setattr(
        chat_module,
        "local_plan",
        unexpected_model_call,
    )

    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": language,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["method"] == "rules"
    assert expected_text in data["answer"]
    assert data["jobs"] == []
    assert data["matches"] is None

def test_chat_llm_fallback_geographic_restriction(
    client,
    matching_catalog,
    monkeypatch,
):
    from app.api import chat as chat_module

    monkeypatch.setattr(
        chat_module.settings,
        "LOCAL_CHAT_MODEL_ENABLED",
        True,
    )

    def unavailable(message):
        pytest.fail("Model must not run for unsupported locations")

    monkeypatch.setattr(
        chat_module,
        "local_plan",
        unavailable,
    )

    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": "Find jobs in Taiwan",
            "language": "en",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["method"] == "rules"
    assert "Israeli job market" in data["answer"]
    assert data["jobs"] == []
    assert data["matches"] is None

@pytest.mark.parametrize(
    "message,language,expected_location",
    [
        ("Find jobs in Haifa", "en", "Haifa"),
        ("Find jobs in Tel Aviv", "en", "Tel Aviv"),
        ("חפש משרות בחיפה", "he", "Haifa"),
        ("חפש משרות בתל אביב", "he", "Tel Aviv"),
    ],
)
def test_chat_local_llm_preserves_location(
    client,
    matching_catalog,
    monkeypatch,
    message,
    language,
    expected_location,
):
    from app.api import chat as chat_module
    from app.agents.router import Plan

    monkeypatch.setattr(
        chat_module.settings,
        "LOCAL_CHAT_MODEL_ENABLED",
        True,
    )

    monkeypatch.setattr(
        chat_module,
        "local_plan",
        unexpected_model_call,
    )

    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": language,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["method"] == "rules"
    assert data["jobs"]

    assert all(
        expected_location.casefold()
        in job["location"].casefold()
        for job in data["jobs"]
    )

@pytest.mark.parametrize(
    "model_intent",
    ["jobs", "matches", "help", "learning", "profile"],
)
@pytest.mark.parametrize(
    "message,language,expected_text",
    [
        ("Find jobs in Taiwan", "en", "Israeli job market"),
        ("חפש משרות בטייוואן", "he", "בישראל בלבד"),
    ],
)
def test_chat_geographic_guard_independent_of_llm_intent(
    client,
    matching_catalog,
    monkeypatch,
    model_intent,
    message,
    language,
    expected_text,
):
    from app.api import chat as chat_module
    from app.agents.router import Plan

    monkeypatch.setattr(
        chat_module.settings,
        "LOCAL_CHAT_MODEL_ENABLED",
        True,
    )

    monkeypatch.setattr(
        chat_module,
        "local_plan",
        unexpected_model_call,
    )

    owner = create_authenticated_user(client)

    response = client.post(
        "/api/v1/chat",
        headers=owner["headers"],
        json={
            "message": message,
            "language": language,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert expected_text in data["answer"]
    assert data["jobs"] == []
    assert data["matches"] is None
    assert data["learning"] is None
    assert data["courses"] == []


def unexpected_model_call(message):
    pytest.fail("Model must not run for explicit geographic requests")
