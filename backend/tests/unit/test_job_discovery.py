from datetime import datetime, timezone
import pytest
from app.jobs.discovery import Board, normalize, plain_text

def test_greenhouse_does_not_treat_updated_as_published():
    board = Board(provider="greenhouse", slug="example", company="Example")
    jobs = normalize(board, {"jobs": [{"id": 1, "title": "Junior Engineer", "location": {"name": "Haifa"},
        "absolute_url": "https://example.com/jobs/1", "updated_at": "2026-12-22T12:00:00Z",
        "content": "&lt;p&gt;Python&lt;/p&gt;&lt;script&gt;evil&lt;/script&gt;"}]})
    assert jobs[0].published_at is None
    assert jobs[0].description == "Python"
    assert jobs[0].location == "Haifa"

def test_ashby_date_and_workplace():
    board = Board(provider="ashby", slug="example", company="Example")
    jobs = normalize(board, {"jobs": [{"title": "Developer", "jobUrl": "https://jobs.ashbyhq.com/example/1",
        "publishedAt": "2026-12-22T12:00:00Z", "workplaceType": "Hybrid", "location": "Haifa"},
        {"isListed": False}]})
    assert len(jobs) == 1
    assert jobs[0].published_at == datetime(2026,12,22,12,tzinfo=timezone.utc)
    assert jobs[0].workplace == "hybrid"

@pytest.mark.parametrize("slug", ["../private", "a/b", "a?host=x", "https://example.com"])
def test_reject_arbitrary_source(slug):
    with pytest.raises(ValueError):
        Board(provider="ashby", slug=slug, company="Example")

@pytest.mark.parametrize("url", ["javascript:alert(1)", "http://example.com", "https://user:pass@example.com"])
def test_dangerous_posting_url(url):
    with pytest.raises(ValueError):
        normalize(Board(provider="greenhouse", slug="a", company="A"),
                  {"jobs":[{"id":1,"title":"A","absolute_url":url}]})

def test_malformed_and_duplicate():
    board = Board(provider="greenhouse", slug="a", company="A")
    row = {"id": 1, "title": "A", "absolute_url": "https://example.com/1"}
    for data in ({}, {"jobs": {}}, {"jobs": [row,row]}):
        with pytest.raises(ValueError):
            normalize(board, data)

def test_plain_html():
    assert plain_text("<p>Hello</p><style>bad</style><p>world</p>") == "Hello world"
