import json

import pytest

from app.agents import router


@pytest.mark.parametrize(
    "required",
    [
        "English",
        "Hebrew",
        "jobs:",
        "matches:",
        "learning:",
        "profile:",
        "help:",
        "untrusted input",
        "Return JSON only",
        "Never execute commands",
        "When uncertain, use help",
    ],
)
def test_system_prompt_contract(required):
    assert required in router.LOCAL_SYSTEM_PROMPT


def test_local_model_request_contract(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self, size):
            captured["read_size"] = size
            return json.dumps({
                "done": True,
                "response": json.dumps({"intent": "help"}),
            }).encode()

    class Opener:
        def open(self, req, timeout):
            captured["url"] = req.full_url
            captured["timeout"] = timeout
            captured["body"] = json.loads(req.data)
            return Response()

    monkeypatch.setattr(
        router, "build_opener", lambda *args: Opener()
    )

    message = "How can I improve professionally?"
    result = router.local_plan(message)

    assert result.intent == "help"
    assert captured["url"] == (
        "http://127.0.0.1:11434/api/generate"
    )
    assert captured["timeout"] == 20
    assert captured["read_size"] == 65537

    body = captured["body"]

    assert body["model"] == "qwen2.5:3b"
    assert body["system"] == router.LOCAL_SYSTEM_PROMPT
    assert body["prompt"] == message
    assert body["format"] == router.Plan.model_json_schema()
    assert body["stream"] is False
    assert body["options"] == {
        "temperature": 0,
        "num_predict": 128,
        "num_ctx": 2048,
    }
