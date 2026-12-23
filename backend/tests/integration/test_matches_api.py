from datetime import datetime, timezone
from uuid import UUID
import pymupdf
from app.jobs.discovery import Board, Posting
from app.jobs.repository import refresh
from app.services.analysis_service import process_analysis
from test_resumes import create_authenticated_user

def test_reviewed_owner_rankings(client,db_session):
    owner=create_authenticated_user(client)
    other=create_authenticated_user(client)
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((40,40),"Example Person\nSkills: Python")
        data=pdf.tobytes()
    uploaded=client.post("/api/v1/resumes",headers=owner["headers"],files={"file":("cv.pdf",data,"application/pdf")})
    requested=client.post(f"/api/v1/resumes/{uploaded.json()['id']}/analyses",headers=owner["headers"])
    assert process_analysis(db_session,UUID(requested.json()["id"]))
    path=requested.headers["location"]
    assert client.get(path+"/matches",headers=other["headers"]).status_code==404
    assert client.get(path+"/matches",headers=owner["headers"]).status_code==409
    profile=client.get(path+"/profile",headers=owner["headers"]).json()
    profile["profile_data"]["skills"][0]["review_status"]="confirmed"
    assert client.put(path+"/profile",headers=owner["headers"],json={"revision":1,"profile_data":profile["profile_data"]}).status_code==200
    assert client.post(path+"/profile/confirm",headers=owner["headers"],json={"revision":2}).status_code==200
    board=Board(provider="ashby",slug="match-demo",company="Demo")
    base=dict(location="Haifa",url="https://example.com/job",published_at=datetime.now(timezone.utc))
    refresh(db_session,board,[Posting(external_id="a",title="Python Developer",description="Python",**base),
                              Posting(external_id="b",title="React Developer",description="React",**base)])
    response=client.get(path+"/matches?region=north_israel&max_age_days=14",headers=owner["headers"])
    assert response.status_code==200
    assert response.headers["cache-control"]=="no-store"
    payload=response.json()
    assert payload["items"][0]["job"]["title"]=="Python Developer"
    assert payload["items"][0]["score"]==100
    assert payload["items"][1]["unconfirmed_or_missing_skills"]==["react"]

    job_id=payload["items"][1]["job"]["id"]
    learning_path=path+f"/jobs/{job_id}/learning"
    assert client.get(learning_path,headers=other["headers"]).status_code==404
    learning=client.get(learning_path,headers=owner["headers"])
    assert learning.status_code==200
    assert learning.headers["cache-control"]=="no-store"
    assert learning.json()["resources"][0]["covers"]==["react"]
    assert learning.json()["uncovered_skills"]==[]
    response=client.post("/api/v1/chat",headers=owner["headers"],
                         json={"message":"Find relevant jobs in north","analysis_id":requested.json()["id"]})
    assert response.status_code==200 and response.json()["matches"]["items"][0]["score"]==100
    response=client.post("/api/v1/chat",headers=owner["headers"],
                         json={"message":"Find courses","analysis_id":requested.json()["id"],"job_id":job_id})
    assert response.status_code==200 and response.json()["learning"]["resources"][0]["covers"]==["react"]
    assert client.get(path+"/matches?workplace=hybrid&location=Haifa",headers=owner["headers"]).status_code==200
    assert client.get("/api/v1/jobs?query=Python&workplace=unknown",headers=owner["headers"]).status_code==200
    from uuid import uuid4
    assert client.get(path+f"/jobs/{uuid4()}/learning",headers=owner["headers"]).status_code==404
