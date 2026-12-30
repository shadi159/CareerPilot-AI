from app.jobs.discovery import Board, Posting
from app.jobs.repository import refresh
from test_resumes import create_authenticated_user

def test_chat_bilingual_search_and_auth(client,db_session):
    owner=create_authenticated_user(client)
    board=Board(provider="ashby",slug="chat-demo",company="Demo")
    refresh(db_session,board,[Posting(external_id="n",title="Software",location="Haifa",url="https://example.com/n"),
                            Posting(external_id="c",title="Software",location="Tel Aviv",url="https://example.com/c")])
    body={"message":"חפש משרות בצפון","language":"he"}
    assert client.post("/api/v1/chat",json=body).status_code==401
    response=client.post("/api/v1/chat",json=body,headers=owner["headers"])
    assert response.status_code==200
    assert response.headers["cache-control"]=="no-store"
    assert response.json()["method"]=="rules"
    assert [j["location"] for j in response.json()["jobs"]]==["Haifa"]

def test_chat_llm_fallback_and_help(client,monkeypatch):
    from app.core.config import settings
    from app.api import chat
    owner=create_authenticated_user(client)
    monkeypatch.setattr(settings,"LOCAL_CHAT_MODEL_ENABLED",True)
    def unavailable(message):raise OSError("offline")
    monkeypatch.setattr(chat,"local_plan",unavailable)
    response=client.post("/api/v1/chat",json={"message":"What should I do next in my career?"},headers=owner["headers"])
    assert response.status_code==200
    assert response.json()["method"]=="rules_fallback"
    from app.agents.router import Plan
    monkeypatch.setattr(chat,"local_plan",lambda message:Plan(intent="help"))
    assert client.post("/api/v1/chat",json={"message":"What should I do next in my career?"},headers=owner["headers"]).json()["method"]=="local_llm"

def test_chat_targeted_course_and_junior_filter(client,db_session):
    owner=create_authenticated_user(client)
    board=Board(provider="ashby",slug="topic-demo",company="Demo")
    refresh(db_session,board,[Posting(external_id="a",title="Junior Python Developer",location="Haifa",url="https://example.com/a"),
                            Posting(external_id="b",title="Senior Python Developer",location="Haifa",url="https://example.com/b"),
                            Posting(external_id="c",title="Junior React Developer",location="Haifa",url="https://example.com/c")])
    response=client.post("/api/v1/chat",json={"message":"Find Junior Python jobs in north"},headers=owner["headers"])
    assert response.status_code==200
    assert [j["title"] for j in response.json()["jobs"]]==["Junior Python Developer"]
    result=client.post("/api/v1/chat",json={"message":"Find Deep Learning courses"},headers=owner["headers"])
    assert result.status_code==200 and result.json()["courses"][0]["provider"]=="PyTorch"
    assert client.get("/api/v1/jobs?query=%25",headers=owner["headers"]).json()==[]
    assert client.get("/api/v1/jobs",params={"query":"' OR 1=1 --"},headers=owner["headers"]).json()==[]
