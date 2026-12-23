from pydantic import SecretStr
from app.core.config import settings
from app.api import automation
from app.automation.job_refresh import RefreshBusy

def test_operator_auth_and_partial_failures(client,monkeypatch):
    path="/api/v1/internal/jobs/refresh"
    monkeypatch.setattr(settings,"AUTOMATION_TOKEN",None)
    assert client.post(path).status_code==404
    monkeypatch.setattr(settings,"AUTOMATION_TOKEN",SecretStr("a"*40))
    assert client.post(path).status_code==403
    assert client.post(path,headers={"X-Automation-Token":"wrong"}).status_code==403
    headers={"X-Automation-Token":"a"*40}
    monkeypatch.setattr(automation,"run_refresh",lambda path:[{"provider":"ashby","board":"demo","status":"ok","count":1}])
    assert client.post(path,headers=headers).json()[0]["count"]==1
    monkeypatch.setattr(automation,"run_refresh",lambda path:[{"provider":"ashby","board":"demo","status":"failed","count":None}])
    assert client.post(path,headers=headers).status_code==502
    def busy(path):raise RefreshBusy()
    monkeypatch.setattr(automation,"run_refresh",busy)
    assert client.post(path,headers=headers).status_code==409
