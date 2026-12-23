import sys
from contextlib import contextmanager
import pytest
from app.automation import job_refresh
from app.jobs import sync
from app.jobs.discovery import Board
from app.core.config import settings
from pydantic import SecretStr

def config(tmp_path):
    path=tmp_path/"boards.json"
    path.write_text('[{"provider":"ashby","slug":"a","company":"A"},{"provider":"greenhouse","slug":"b","company":"B"}]')
    return path

def test_load_config_size_and_duplicates(tmp_path):
    p=tmp_path/"bad.json"
    p.write_text("x"*70000)
    with pytest.raises(ValueError):job_refresh.load_boards(p)
    p.write_text('[{"provider":"ashby","slug":"a","company":"A"},{"provider":"ashby","slug":"a","company":"B"}]')
    with pytest.raises(ValueError):job_refresh.load_boards(p)

def test_refresh_failure_isolated_and_lock_released(tmp_path,monkeypatch):
    released=[]
    class Lock:
        def scalar(self,stmt):return True
        def execute(self,stmt):released.append(str(stmt))
    class Engine:
        @contextmanager
        def connect(self):yield Lock()
    @contextmanager
    def session():yield object()
    def fetch(board):
        if board.slug=="b":raise OSError("unavailable")
        return []
    monkeypatch.setattr(job_refresh,"engine",Engine())
    monkeypatch.setattr(job_refresh,"SessionLocal",session)
    monkeypatch.setattr(job_refresh,"fetch",fetch)
    monkeypatch.setattr(job_refresh,"refresh",lambda db,board,postings: len(postings))
    assert [r["status"] for r in job_refresh.run_refresh(config(tmp_path))]==["ok","failed"]
    assert released==["SELECT pg_advisory_unlock(724985011)"]
    monkeypatch.setattr(Lock,"scalar",lambda *args:False)
    with pytest.raises(job_refresh.RefreshBusy):job_refresh.run_refresh(config(tmp_path))

def test_cli_direct_and_make(tmp_path,monkeypatch,capsys):
    @contextmanager
    def session():yield object()
    path=config(tmp_path)
    monkeypatch.setattr(sync,"SessionLocal",session)
    monkeypatch.setattr(sync,"fetch",lambda board:[])
    monkeypatch.setattr(sync,"refresh",lambda db,board,rows:len(rows))
    monkeypatch.setattr(sys,"argv",["sync",str(path)])
    assert sync.main()==0
    assert "ashby/a: 0 open postings" in capsys.readouterr().out
    monkeypatch.setattr(settings,"MAKE_WEBHOOK_URL",SecretStr("https://hook.eu1.make.com/demo"))
    monkeypatch.setattr(settings,"MAKE_WEBHOOK_KEY",SecretStr("a"*32))
    def fake_make(board,url,key):
        if board.slug=="b":raise ValueError("secret must not be printed")
        return []
    monkeypatch.setattr(sync,"fetch_through_make",fake_make)
    monkeypatch.setattr(sys,"argv",["sync",str(path),"--via-make"])
    assert sync.main()==1
    assert "secret must not be printed" not in capsys.readouterr().out
    monkeypatch.setattr(settings,"MAKE_WEBHOOK_URL",None)
    with pytest.raises(SystemExit):sync.main()

def test_cli_rejects_large_config(tmp_path,monkeypatch):
    p=tmp_path/"large.json";p.write_text("["+",".join(['{"provider":"ashby","slug":"a","company":"A"}']*101)+"]")
    monkeypatch.setattr(sys,"argv",["sync",str(p)])
    with pytest.raises(SystemExit):sync.main()
