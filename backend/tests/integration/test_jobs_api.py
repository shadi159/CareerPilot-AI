from datetime import datetime, timezone
from app.jobs.discovery import Board, Posting
from app.jobs.repository import refresh

def test_catalog_refresh_and_access(client, db_session):
    board = Board(provider="ashby", slug="synthetic", company="Synthetic")
    assert client.get("/api/v1/jobs").status_code == 401
    data = {"email": "catalog@example.com", "full_name": "Catalog User", "password": "test-password-123"}
    assert client.post("/api/v1/auth/register", json=data).status_code == 201
    token = client.post("/api/v1/auth/login", json={k: data[k] for k in ("email", "password")}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    posting = Posting(external_id="one", title="Junior Python", location="Haifa", workplace="hybrid",
                      url="https://example.com/job", published_at=datetime.now(timezone.utc))
    refresh(db_session, board, [posting])
    response = client.get("/api/v1/jobs?location=Haifa&max_age_days=14", headers=headers)
    assert response.status_code == 200
    assert len(client.get("/api/v1/jobs?region=north_israel", headers=headers).json()) == 1
    result = response.json()
    assert len(result) == 1
    job_id = result[0]["id"]
    assert client.get(f"/api/v1/jobs/{job_id}", headers=headers).status_code == 200
    refresh(db_session, board, [posting.model_copy(update={"title": "Junior Engineer"})])
    assert client.get(f"/api/v1/jobs/{job_id}", headers=headers).json()["title"] == "Junior Engineer"
    refresh(db_session, board, [])
    assert client.get(f"/api/v1/jobs/{job_id}", headers=headers).status_code == 404

def test_verified_leads_delta_and_sources(client, db_session):
    from datetime import timedelta
    from app.jobs.lead_sources import VerifiedLead, import_leads
    from app.models.job import Job
    from sqlalchemy import select
    source_data = {"email":"leads@example.com","full_name":"Lead User","password":"test-password-123"}
    assert client.post("/api/v1/auth/register",json=source_data).status_code==201
    token=client.post("/api/v1/auth/login",json={k:source_data[k] for k in ("email","password")}).json()["access_token"]
    headers={"Authorization":f"Bearer {token}"}
    assert client.get("/api/v1/jobs/sources").status_code==401
    assert len(client.get("/api/v1/jobs/sources",headers=headers).json())>=6
    assert client.get("/api/v1/analyses/learning/catalog").status_code==401
    courses=client.get("/api/v1/analyses/learning/catalog",headers=headers).json()
    assert {"Make Academy","Hugging Face"} <= {r["provider"] for r in courses}
    old=datetime.now(timezone.utc)-timedelta(days=4)
    lead=VerifiedLead(source="linkedin",company="Synthetic",title="Junior Python",location="Haifa",
        workplace="hybrid",description="Python",official_url="https://careers.example.com/jobs/real-id",published_at=old)
    assert import_leads(db_session,[lead])==1
    second=lead.model_copy(update={"source":"alljobs","published_at":old+timedelta(days=1)})
    assert import_leads(db_session,[second])==1
    row=db_session.scalar(select(Job).where(Job.url==lead.official_url))
    assert row.discovery_source=="alljobs" and row.published_at==old
    listed=client.get("/api/v1/jobs?max_age_days=14&region=north_israel",headers=headers).json()
    assert any(j["discovery_source"]=="alljobs" for j in listed)
    assert import_leads(db_session,[second.model_copy(update={"active":False})])==1
    db_session.expire_all()
    assert not db_session.scalar(select(Job).where(Job.url==lead.official_url)).active

    # Subsequent official ATS sync replaces an exact URL imported from a lead.
    assert import_leads(db_session,[lead])==1
    board=Board(provider="ashby",slug="verified-lead-duplicate",company="Synthetic")
    refresh(db_session,board,[lead.posting()])
    db_session.expire_all()
    assert len(db_session.scalars(select(Job).where(Job.url==lead.official_url,Job.active.is_(True))).all())==1
    assert import_leads(db_session,[lead])==0
