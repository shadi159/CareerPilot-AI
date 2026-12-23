from app.core.config import settings
import jwt
from datetime import datetime,timedelta,timezone
from uuid import uuid4

def test_validation_headers_and_large_auth_body(client):
    response=client.post("/api/v1/auth/login",json={"email":"bad","password":"secret-test"})
    assert response.status_code==422
    assert response.headers["cache-control"]=="no-store"
    assert response.headers["x-content-type-options"]=="nosniff"
    assert "secret-test" not in response.text
    assert client.post("/api/v1/auth/login",content=b"x"*33000).status_code==413

def test_login_throttle_and_no_raw_identity(client,db_session):
    from app.models import AuthAttempt
    from sqlalchemy import select
    for i in range(20):
        assert client.post("/api/v1/auth/login",json={"email":"unknown@example.com","password":"wrong"}).status_code==401
    response=client.post("/api/v1/auth/login",json={"email":"unknown@example.com","password":"wrong"})
    assert response.status_code==429 and response.headers["retry-after"]=="300"
    assert all(len(record.key)==64 for record in db_session.scalars(select(AuthAttempt)).all())

def test_wrong_jwt_audience_and_none_algorithm(client):
    now=datetime.now(timezone.utc)
    claims={"sub":str(uuid4()),"iat":now,"exp":now+timedelta(minutes=1),"type":"access","iss":"careerpilot-ai","aud":"wrong"}
    token=jwt.encode(claims,settings.JWT_SECRET_KEY.get_secret_value(),algorithm="HS256")
    assert client.get("/api/v1/auth/me",headers={"Authorization":"Bearer "+token}).status_code==401
    token=jwt.encode(claims,key="",algorithm="none")
    assert client.get("/api/v1/auth/me",headers={"Authorization":"Bearer "+token}).status_code==401
