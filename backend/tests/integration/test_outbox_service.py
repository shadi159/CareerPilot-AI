from datetime import timedelta
from sqlalchemy import select
from app.models import OutboxEvent, ResumeAnalysis
from app.services.analysis_service import request_analysis,now
from app.services.outbox_service import claim_events,settle,publish_batch,recover_leases
from test_analysis_service import uploaded

def test_idempotent_outbox_publish(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    sent=[]
    assert publish_batch(db_session,lambda a,e:sent.append((a,e)))==1
    assert sent[0][0]==analysis.id
    assert publish_batch(db_session,lambda a,e:sent.append((a,e)))==0
    event=db_session.scalar(select(OutboxEvent).where(OutboxEvent.aggregate_id==analysis.id))
    assert event.status=="published" and event.attempts==1

def test_retry_and_stale_lease(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    first=claim_events(db_session)[0]
    event=db_session.get(OutboxEvent,first.event_id)
    # Use a future observation clock to expire the lease without breaking DB constraints.
    import app.services.outbox_service as service
    from unittest.mock import patch
    with patch.object(service,"now",return_value=now()+timedelta(seconds=120)):
        assert recover_leases(db_session)==1
        assert not settle(db_session,first,published=True)
        # next_attempt_at is later than the expired lease's recovery timestamp
    with patch.object(service,"now",return_value=now()+timedelta(seconds=240)):
        second=claim_events(db_session)[0]
        assert second.lease!=first.lease
    with patch.object(service,"now",return_value=now()+timedelta(seconds=241)):
        assert settle(db_session,second,published=True)
    assert event.status=="published"

def test_final_dispatch_failure_marks_pending_analysis_failed(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    event=db_session.scalar(select(OutboxEvent).where(OutboxEvent.aggregate_id==analysis.id))
    event.max_attempts=1
    db_session.commit()
    delivery=claim_events(db_session)[0]
    assert settle(db_session,delivery,published=False)
    assert event.status=="failed"
    assert db_session.get(ResumeAnalysis,analysis.id).error_code=="TASK_DISPATCH_FAILED"


def test_publication_failure_requeues(db_session,uploaded):
    user,resume=uploaded
    analysis=request_analysis(db_session,user.id,resume.id)
    def fail(*args):raise RuntimeError("secret")
    assert publish_batch(db_session,fail)==0
    event=db_session.scalar(select(OutboxEvent).where(OutboxEvent.aggregate_id==analysis.id))
    assert event.status=="pending" and event.attempts==1
    assert event.last_error=="Task publication failed."
