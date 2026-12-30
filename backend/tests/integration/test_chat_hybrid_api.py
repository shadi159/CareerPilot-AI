import pytest

from app.api import chat
from app.agents.router import Plan
from test_resumes import create_authenticated_user


@pytest.mark.parametrize(
    "message",
    [
        "Hello",
        "שלום",
        "Find Python jobs",
        "Find jobs matching my skills",
        "חפש משרות בצפון",
        "Recommend Python courses",
        "אני רוצה לעדכן את קורות החיים",
        "Find jobs in Taiwan",
        "חפש משרות בגרמניה",
    ],
)
def test_explicit_requests_skip_model(client, monkeypatch, message):
    owner = create_authenticated_user(client)

    monkeypatch.setattr(
        chat.settings, "LOCAL_CHAT_MODEL_ENABLED", True
    )

    def unexpected_call(message):
        pytest.fail("Local model should not have been called")

    monkeypatch.setattr(chat, "local_plan", unexpected_call)

    response = client.post(
        "/api/v1/chat",
        json={"message": message},
        headers=owner["headers"],
    )

    assert response.status_code == 200
    assert response.json()["method"] == "rules"


@pytest.mark.parametrize(
    "message",
    [
        "What should I do next in my career?",
        "איך אני יכול להתקדם מקצועית?",
    ],
)
@pytest.mark.parametrize("enabled", [True, False])
def test_ambiguous_request_model_selection(
    client, monkeypatch, message, enabled
):
    owner = create_authenticated_user(client)
    calls = []

    monkeypatch.setattr(
        chat.settings, "LOCAL_CHAT_MODEL_ENABLED", enabled
    )

    def classifier(value):
        calls.append(value)
        return Plan(intent="help")

    monkeypatch.setattr(chat, "local_plan", classifier)

    response = client.post(
        "/api/v1/chat",
        json={"message": message},
        headers=owner["headers"],
    )

    assert response.status_code == 200
    assert response.json()["method"] == (
        "local_llm" if enabled else "rules"
    )
    assert calls == ([message] if enabled else [])
