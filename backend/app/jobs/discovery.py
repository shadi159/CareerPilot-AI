"""Read public ATS boards. No credentials, arbitrary destinations or applications."""
from datetime import datetime
from html.parser import HTMLParser
import json
import re
from typing import Literal
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

from pydantic import BaseModel, Field, field_validator

MAX_BYTES = 8 * 1024 * 1024
MAX_JOBS = 5000

class Board(BaseModel):
    provider: Literal["greenhouse", "ashby"]
    slug: str = Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    company: str = Field(min_length=1, max_length=255)

    @property
    def endpoint(self) -> str:
        if self.provider == "greenhouse":
            return f"https://boards-api.greenhouse.io/v1/boards/{self.slug}/jobs?content=true"
        return f"https://api.ashbyhq.com/posting-api/job-board/{self.slug}"

class Posting(BaseModel):
    external_id: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=255)
    location: str = Field(default="", max_length=500)
    workplace: Literal["unknown", "remote", "hybrid", "onsite"] = "unknown"
    description: str = Field(default="", max_length=50000)
    url: str = Field(max_length=2000)
    published_at: datetime | None = None

    @field_validator("url")
    @classmethod
    def secure_url(cls, value):
        if "\\" in value or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Invalid URL characters")
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Expected an absolute HTTPS posting URL")
        return value

    @field_validator("published_at")
    @classmethod
    def timezone_required(cls, value):
        if value is not None and value.utcoffset() is None:
            raise ValueError("Posting timestamp requires a timezone")
        return value

class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        elif tag in {"p", "div", "li", "br", "h1", "h2", "h3"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.hidden:
            self.hidden -= 1
        else:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

def plain_text(value):
    from html import unescape
    parser = _Text()
    parser.feed(unescape(str(value or "")[:200000]))
    return re.sub(r"\s+", " ", "".join(parser.parts)).strip()[:50000]

def normalize(board: Board, payload: dict) -> list[Posting]:
    rows = payload.get("jobs") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or len(rows) > MAX_JOBS:
        raise ValueError("Invalid or oversized board response")
    records = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Malformed posting")
        if board.provider == "ashby":
            if row.get("isListed") is False:
                continue
            url = row["jobUrl"]
            external_id = str(row.get("id") or urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1])
            if not external_id:
                raise ValueError("Missing posting ID")
            workplace = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite"}.get(
                str(row.get("workplaceType", "")).lower().replace("-", ""), "unknown")
            if workplace == "unknown" and row.get("isRemote") is True:
                workplace = "remote"
            data = Posting(external_id=external_id, title=row["title"], location=row.get("location") or "",
                           workplace=workplace, description=plain_text(row.get("descriptionHtml") or row.get("descriptionPlain")),
                           url=url, published_at=row.get("publishedAt"))
        else:
            # updated_at is NOT the original publication date.
            data = Posting(external_id=str(row["id"]), title=row["title"],
                           location=(row.get("location") or {}).get("name", ""),
                           description=plain_text(row.get("content")), url=row["absolute_url"],
                           published_at=row.get("first_published"))
        if data.external_id in records:
            raise ValueError("Duplicate external job ID")
        records[data.external_id] = data
    return list(records.values())

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def fetch(board: Board) -> list[Posting]:
    req = Request(board.endpoint, headers={"Accept": "application/json", "User-Agent": "CareerPilotAI/1.0"})
    with build_opener(_NoRedirect()).open(req, timeout=15) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("Board response exceeds byte limit")
    return normalize(board, json.loads(body))
