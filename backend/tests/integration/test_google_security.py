from datetime import datetime,timedelta,timezone
import pytest
from sqlalchemy import select
from app.api import google_auth
from app.core.config import settings
from app.models import User,GoogleChallenge
from app.services.google_identity import digest_nonce

ORIGIN="http://localhost:8080"
HEADERS={"Origin":ORIGIN}
PATH="/api/v1/auth/google"

@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(settings,"GOOGLE_CLIENT_ID","fake-client.apps.googleusercontent.com")
    monkeypatch.setattr(settings,"GOOGLE_ALLOWED_ORIGIN",ORIGIN)

def test_config_disabled_and_origin_protection(client,monkeypatch):
    monkeypatch.setattr(settings,"GOOGLE_CLIENT_ID",None)
    assert client.post(PATH+"/challenge",headers=HEADERS).status_code==404
    monkeypatch.setattr(settings,"GOOGLE_CLIENT_ID","fake")
    assert client.post(PATH+"/challenge",headers={"Origin":"https://evil.example"}).status_code==403

def test_google_login_and_one_time_nonce(client,db_session,monkeypatch,configured):
    data=client.post(PATH+"/challenge",headers=HEADERS)
    assert data.status_code==200
    nonce=data.json()["nonce"]
    assert "HttpOnly" in data.headers["set-cookie"] and "SameSite=strict" in data.headers["set-cookie"]
    stored=db_session.get(GoogleChallenge,digest_nonce(nonce))
    assert stored is not None and stored.digest!=nonce
    def verify(credential,client_id,supplied):
        assert client_id==settings.GOOGLE_CLIENT_ID and supplied==nonce
        return {"sub":"google-test-123","email":"google@example.com","name":"Google Person","email_verified":True}
    monkeypatch.setattr(google_auth,"verify_google",verify)
    body={"credential":"synthetic-token","nonce":nonce}
    login=client.post(PATH,json=body,headers=HEADERS)
    assert login.status_code==200
    token=login.json()["access_token"]
    assert client.get("/api/v1/auth/me",headers={"Authorization":"Bearer "+token}).json()["email"]=="google@example.com"
    client.cookies.set("cp_google_nonce",nonce)
    assert client.post(PATH,json=body,headers=HEADERS).status_code==403
    assert client.post("/api/v1/auth/login",json={"email":"google@example.com","password":"not-the-password"}).status_code==401

def test_email_collision_cannot_takeover_password_account(client,monkeypatch,configured):
    assert client.post("/api/v1/auth/register",json={"email":"existing@example.com","full_name":"Existing User","password":"long-strong-pass"}).status_code==201
    nonce=client.post(PATH+"/challenge",headers=HEADERS).json()["nonce"]
    monkeypatch.setattr(google_auth,"verify_google",lambda *args:{"sub":"different","email":"existing@example.com","name":"Different"})
    result=client.post(PATH,json={"credential":"synthetic-token","nonce":nonce},headers=HEADERS)
    assert result.status_code==409
    assert client.post("/api/v1/auth/login",json={"email":"existing@example.com","password":"long-strong-pass"}).status_code==200

def test_expired_and_mismatched_challenge(client,db_session,monkeypatch,configured):
    nonce=client.post(PATH+"/challenge",headers=HEADERS).json()["nonce"]
    assert client.post(PATH,json={"credential":"synthetic-token","nonce":"x"*43},headers=HEADERS).status_code==403
    challenge=db_session.get(GoogleChallenge,digest_nonce(nonce))
    challenge.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)
    db_session.commit()
    monkeypatch.setattr(google_auth,"verify_google",lambda *args:{"sub":"demo","email":"demo@example.com","name":"Demo"})
    assert client.post(PATH,json={"credential":"synthetic-token","nonce":nonce},headers=HEADERS).status_code==403
