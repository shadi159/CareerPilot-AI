"""Pull public board data through a Make scenario without exposing CareerPilot."""
import json
import re
from urllib.parse import urlsplit
from urllib.request import Request, build_opener
from app.jobs.discovery import Board, Posting, normalize, MAX_BYTES, _NoRedirect

def validate_make_url(url: str) -> str:
    parsed=urlsplit(url)
    if (parsed.scheme!="https" or not parsed.hostname or
        not re.fullmatch(r"hook(?:\.[a-z0-9-]+)?\.make\.com",parsed.hostname) or
        parsed.username or parsed.password or parsed.port not in (None,443) or
        not re.fullmatch(r"/[A-Za-z0-9_-]+",parsed.path) or parsed.query or parsed.fragment):
        raise ValueError("Expected a Make HTTPS custom webhook URL")
    return url

def fetch_through_make(board: Board,url: str,api_key:str)->list[Posting]:
    endpoint=validate_make_url(url)
    if not 16<=len(api_key)<=256 or any(ord(c)<32 or ord(c)>126 for c in api_key):
        raise ValueError("Invalid Make webhook key")
    req=Request(endpoint,data=json.dumps({"provider":board.provider,"slug":board.slug}).encode(),
                headers={"Content-Type":"application/json","Accept":"application/json","x-make-apikey":api_key})
    with build_opener(_NoRedirect()).open(req,timeout=45) as response:
        body=response.read(MAX_BYTES+1)
    if len(body)>MAX_BYTES:
        raise ValueError("Make response too large")
    envelope=json.loads(body)
    if not isinstance(envelope,dict) or envelope.get("provider")!=board.provider or envelope.get("slug")!=board.slug:
        raise ValueError("Make response does not match requested board")
    return normalize(board,envelope["payload"])
