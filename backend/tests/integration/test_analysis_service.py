from uuid import uuid4
import pytest
import pymupdf
from sqlalchemy import select
from app.models import Resume, User, ResumeAnalysis, ResumeProfile, OutboxEvent
from app.services.analysis_service import (
    request_analysis, claim_analysis, process_analysis, owned_analysis, list_analyses,
    AnalysisNotFound, AnalysisConflict,
)

@pytest.fixture
def uploaded(db_session):
    user=User(email=f"{uuid4()}@example.com",full_name="Example User",password_hash="test")
    db_session.add(user)
    db_session.flush()
    with pymupdf.open() as pdf:
        page=pdf.new_page()
        page.insert_text((40,40),"Jane Example\nSkills: Python\nEducation\nBSc Computer Science")
        content=pdf.tobytes()
    resume=Resume(user_id=user.id,original_filename="synthetic.pdf",file_extension="pdf",
                  mime_type="application/pdf",file_size=len(content),file_content=content)
    db_session.add(resume)
    db_session.commit()
    return user,resume

def test_request_and_process(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    outbox=db_session.scalar(select(OutboxEvent).where(OutboxEvent.aggregate_id==analysis.id))
    assert outbox.payload=={"analysis_id":str(analysis.id)}
    with pytest.raises(AnalysisConflict):
        request_analysis(db_session,user.id,resume.id)
    with pytest.raises(AnalysisNotFound):
        owned_analysis(db_session,uuid4(),analysis.id)
    assert len(list_analyses(db_session,user.id,resume.id))==1
    assert process_analysis(db_session,analysis.id)
    detail=owned_analysis(db_session,user.id,analysis.id,details=True)
    assert detail.status=="completed"
    assert detail.analysis_result["skills"][0]["normalized_name"]=="python"
    assert db_session.scalar(select(ResumeProfile).where(ResumeProfile.analysis_id==analysis.id)) is not None
    assert not process_analysis(db_session,analysis.id)
    assert not claim_analysis(db_session,analysis.id)

def test_inactive_owner(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    user.is_active=False
    db_session.commit()
    assert not process_analysis(db_session,analysis.id)
    assert db_session.get(ResumeAnalysis,analysis.id).error_code=="USER_INACTIVE"


@pytest.mark.parametrize("kind,expected",[
    ("bad_pdf","TEXT_EXTRACTION_FAILED"),
    ("unsupported","UNSUPPORTED_LANGUAGE"),
    ("inference","MODEL_INFERENCE_FAILED"),
    ("internal","INTERNAL_ERROR"),
])
def test_failure_codes_are_sanitized(db_session,uploaded,monkeypatch,kind,expected):
    import app.services.analysis_service as service
    from app.ml.hybrid_analyzer import UnsupportedLanguageError,InferenceError
    from app.services.extraction import InvalidDocumentError
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    def fail(*args,**kwargs):
        error={"bad_pdf":InvalidDocumentError("private text"),"unsupported":UnsupportedLanguageError("private text"),
               "inference":InferenceError("private model detail"),"internal":RuntimeError("confidential")}[kind]
        raise error
    monkeypatch.setattr(service,"extract_document" if kind=="bad_pdf" else "analyze_document",fail)
    assert process_analysis(db_session,analysis.id)
    result=owned_analysis(db_session,user.id,analysis.id,details=True)
    assert result.status=="failed" and result.error_code==expected
    assert "private" not in result.error_message and "confidential" not in result.error_message
    assert result.analysis_result is None and result.extracted_text is None


def test_finished_history_limit_and_deleted_analysis(db_session,uploaded,monkeypatch):
    import app.services.analysis_service as service
    monkeypatch.setattr(service,"MAX_ANALYSES_PER_RESUME",1)
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    assert process_analysis(db_session,analysis.id)
    with pytest.raises(AnalysisConflict,match="Maximum"):
        request_analysis(db_session,user.id,resume.id)
    with pytest.raises(AnalysisNotFound):
        request_analysis(db_session,uuid4(),resume.id)
    with pytest.raises(AnalysisNotFound):
        list_analyses(db_session,uuid4(),resume.id)
    assert not claim_analysis(db_session,uuid4())
