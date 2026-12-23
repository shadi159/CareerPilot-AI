import json
import pytest
from app.automation.make_pull import validate_make_url, fetch_through_make
from app.jobs.discovery import Board

@pytest.mark.parametrize("url",["http://hook.eu1.make.com/a","https://make.com/a",
    "https://hook.eu1.make.com.evil.org/a","https://hook.eu1.make.com/a?secret=x",
    "https://user@hook.eu1.make.com/a","https://hook.eu1.make.com:444/a"])
def test_make_endpoint_allowlist(url):
    with pytest.raises(ValueError):validate_make_url(url)

def test_make_pulls_only_public_board_and_validates_envelope(monkeypatch):
    from app.automation import make_pull
    board=Board(provider="ashby",slug="demo",company="Demo")
    envelope={"provider":"ashby","slug":"demo","payload":{"jobs":[]}}
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self,n):return json.dumps(envelope).encode()
    class Opener:
        def open(self,req,timeout):
            assert req.full_url=="https://hook.eu1.make.com/abc"
            assert json.loads(req.data)=={"provider":"ashby","slug":"demo"}
            assert req.get_header("X-make-apikey")=="x"*32
            assert timeout==45
            return Response()
    monkeypatch.setattr(make_pull,"build_opener",lambda *args:Opener())
    assert fetch_through_make(board,"https://hook.eu1.make.com/abc","x"*32)==[]
    envelope["slug"]="other"
    with pytest.raises(ValueError):fetch_through_make(board,"https://hook.eu1.make.com/abc","x"*32)
