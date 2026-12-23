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
