import json

import pytest

from app.agents import router
from app.agents.router import rules, should_use_local_model


@pytest.mark.parametrize(
    "message,expected",
    [
        ("Find Python jobs", False),
        ("Find jobs matching my skills", False),
        ("Recommend Python courses", False),
        ("Upload my CV", False),
        ("אני רוצה לעדכן את קורות החיים", False),
        ("אילו משרות מתאימות לי?", False),
        ("חפש משרות בצפון", False),
        ("אני רוצה ללמוד Java", False),
        ("Hello", False),
        ("Hello!", False),
        ("שלום", False),
        ("תודה רבה", False),
        ("", False),
        ("12345", False),
        ("?!", False),
        ("What should I do next in my career?", True),
        ("איך אני יכול להתקדם מקצועית?", True),
    ],
)
def test_hybrid_routing_decision(message, expected):
    assert should_use_local_model(message, rules(message)) == expected


@pytest.mark.parametrize(
    "message,region,workplace",
    [
        ("Find Python jobs", None, None),
        ("Find remote Python jobs", None, "remote"),
        ("Find Python jobs in north", "north_israel", None),
        ("Find hybrid Python jobs", None, "hybrid"),
    ],
)
def test_model_cannot_invent_filters(
    monkeypatch, message, region, workplace
):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self, size):
            return json.dumps({
                "done": True,
                "response": json.dumps({
                    "intent": "jobs",
                    "region": "north_israel",
                    "workplace": "onsite",
                    "query": "Java",
                    "junior": True,
                }),
            }).encode()

    class Opener:
        def open(self, req, timeout):
            return Response()

    monkeypatch.setattr(
        router, "build_opener", lambda *args: Opener()
    )

    result = router.local_plan(message)

    assert result.region == region
    assert result.workplace == workplace
    assert result.query == "Python"
    assert result.junior is False
