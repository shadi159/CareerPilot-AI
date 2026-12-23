from uuid import uuid4
import pymupdf
from app.services.analysis_service import process_analysis
from test_resumes import create_authenticated_user

def test_create_list_and_get_analysis(client,db_session):
    owner=create_authenticated_user(client)
    other=create_authenticated_user(client)
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((40,40),"Example Person\nSkills: Python")
        data=pdf.tobytes()
    response=client.post("/api/v1/resumes",headers=owner["headers"],
                         files={"file":("resume.pdf",data,"application/pdf")})
    assert response.status_code==201
    path=f"/api/v1/resumes/{response.json()['id']}/analyses"
    assert client.post(path).status_code==401
    assert client.post(path,headers=other["headers"]).status_code==404
    requested=client.post(path,headers=owner["headers"])
    assert requested.status_code==202
    assert requested.json()["status"]=="pending"
    detail_path=requested.headers["location"]
    assert client.post(path,headers=owner["headers"]).status_code==409
    assert client.get(detail_path,headers=other["headers"]).status_code==404
    history=client.get(path,headers=owner["headers"]).json()
    assert history["total"]==1 and "extracted_text" not in history["items"][0]
    from uuid import UUID
    assert process_analysis(db_session,UUID(requested.json()["id"]))
    result=client.get(detail_path,headers=owner["headers"])
    assert result.status_code==200
    assert result.headers["cache-control"]=="no-store"
    assert result.json()["status"]=="completed"
    assert result.json()["analysis_result"]["skills"][0]["normalized_name"]=="python"
