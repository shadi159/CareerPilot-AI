from datetime import timedelta
from unittest.mock import patch
from sqlalchemy import select
from app.models import ResumeAnalysis,OutboxEvent
from app.services.analysis_service import request_analysis,claim_analysis,finish_analysis,now
from app.services.recovery_service import recover_analyses,cleanup_outbox
from test_analysis_service import uploaded


def test_pending_timeout_and_duplicate_delivery(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    with patch("app.services.recovery_service.now",return_value=now()+timedelta(minutes=31)):
        assert recover_analyses(db_session)==1
    assert analysis.error_code=="QUEUE_TIMEOUT"
    assert claim_analysis(db_session,analysis.id) is None


def test_processing_timeout_and_late_worker(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    claim=claim_analysis(db_session,analysis.id)
    assert claim is not None
    with patch("app.services.recovery_service.now",return_value=now()+timedelta(minutes=6)):
        assert recover_analyses(db_session)==1
    assert analysis.error_code=="ANALYSIS_TIMEOUT"
    assert not finish_analysis(db_session,claim)


def test_outbox_orphan_cleanup(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    event=db_session.scalar(select(OutboxEvent).where(OutboxEvent.aggregate_id==analysis.id))
    db_session.delete(resume)
    db_session.commit()
    assert cleanup_outbox(db_session)==1
    assert db_session.get(OutboxEvent,event.id) is None
