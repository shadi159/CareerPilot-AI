"""Opt-in end-to-end Stage 5 smoke against a disposable database and local broker.

Requires an already running Valkey and PostgreSQL, applied migrations, pinned
offline model weights, and a separate worker. Never use a development database.
"""
from io import BytesIO
from time import monotonic,sleep
from uuid import uuid4
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import delete
from app.core.config import settings
from app.core.database import SessionLocal
from app.main import app
from app.models import User
from app.services.outbox_service import publish_batch
from app.automation.dispatcher import dispatch


def run():
    if settings.POSTGRES_DB!="careerpilot_stage5_smoke" or settings.POSTGRES_HOST not in ("127.0.0.1","localhost"):
        raise RuntimeError("Use a disposable local careerpilot_stage5_smoke database.")
    email=f"stage5-smoke-{uuid4().hex}@example.com"
    password="SyntheticSmokePassword123!"
    document=Document()
    document.add_heading("Jane Example",0)
    document.add_paragraph("Skills: Python")
    document.add_heading("Projects",1)
    document.add_paragraph("Built web endpoints that accept GET and POST and exchange JSON.")
    document.add_paragraph("כתבתי בדיקות אוטומטיות מבודדות לפונקציות ושיטות בודדות")
    buffer=BytesIO();document.save(buffer)
    try:
        with TestClient(app) as client:
            register=client.post("/api/v1/auth/register",json={
                "email":email,"full_name":"Jane Example","password":password})
            assert register.status_code==201
            token=client.post("/api/v1/auth/login",json={"email":email,"password":password}).json()["access_token"]
            headers={"Authorization":f"Bearer {token}"}
            upload=client.post("/api/v1/resumes",headers=headers,files={"file":(
                "synthetic.docx",buffer.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
            assert upload.status_code==201
            requested=client.post(f"/api/v1/resumes/{upload.json()['id']}/analyses",headers=headers)
            assert requested.status_code==202
            url=requested.headers["location"]
            with SessionLocal() as db:
                assert publish_batch(db,dispatch)==1
            deadline=monotonic()+120
            while monotonic()<deadline:
                state=client.get(url,headers=headers).json()
                if state["status"] in {"completed","failed"}:break
                sleep(.5)
            assert state["status"]=="completed",state.get("error_code")
            assert state["detected_language"]=="mixed"
            skills={skill["normalized_name"]:skill["source"] for skill in state["analysis_result"]["skills"]}
            assert skills=={"python":"explicit","rest_api":"inferred","unit_testing":"inferred"}
            profile=client.get(url+"/profile",headers=headers)
            assert profile.status_code==200 and profile.json()["review_status"]=="draft"
            print("PASS: upload -> queued event -> Valkey -> Celery worker -> bilingual E5 analysis -> profile")
    finally:
        with SessionLocal() as db:
            db.execute(delete(User).where(User.email==email))
            db.commit()


if __name__=="__main__":
    run()
