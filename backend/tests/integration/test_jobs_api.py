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
