"""Lease transactional outbox work and publish without holding database locks."""
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID,uuid4
from typing import Callable
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.constants import OUTBOX_BATCH_SIZE,OUTBOX_LOCK_TIMEOUT_SECONDS
from app.core.enums import OutboxStatus, AnalysisStatus, AnalysisErrorCode
from app.models import ResumeAnalysis, OutboxEvent
from .analysis_service import now, mark_failed

@dataclass(frozen=True)
class Delivery:
    event_id: UUID
    analysis_id: UUID
    lease: str


def claim_events(db:Session)->list[Delivery]:
    try:
        timestamp=now()
        events=db.scalars(select(OutboxEvent).where(
            OutboxEvent.status==OutboxStatus.PENDING,
            OutboxEvent.next_attempt_at<=timestamp
        ).order_by(OutboxEvent.next_attempt_at,OutboxEvent.created_at,OutboxEvent.id)
        .limit(OUTBOX_BATCH_SIZE).with_for_update(skip_locked=True)).all()
        deliveries=[]
        for event in events:
            event.status=OutboxStatus.PUBLISHING
            event.attempts+=1
            event.locked_at=timestamp
            event.updated_at=timestamp
            event.locked_by=str(uuid4())
            deliveries.append(Delivery(event.id,event.aggregate_id,event.locked_by))
        db.commit()
        return deliveries
    except Exception:
        db.rollback()
        raise


def fail_or_retry(db:Session,event:OutboxEvent,timestamp):
    event.locked_at=None
    event.locked_by=None
    event.last_error="Task publication failed."
    event.updated_at=timestamp
    if event.attempts>=event.max_attempts:
        event.status=OutboxStatus.FAILED
        analysis=db.scalar(select(ResumeAnalysis).where(ResumeAnalysis.id==event.aggregate_id)
                           .with_for_update())
        if analysis is not None and analysis.status==AnalysisStatus.PENDING:
            mark_failed(analysis,AnalysisErrorCode.TASK_DISPATCH_FAILED,timestamp)
    else:
        event.status=OutboxStatus.PENDING
        event.next_attempt_at=timestamp+timedelta(seconds=min(2**event.attempts,60))


def settle(db:Session,delivery:Delivery,*,published:bool)->bool:
    try:
        event=db.scalar(select(OutboxEvent).where(OutboxEvent.id==delivery.event_id)
                        .with_for_update().execution_options(populate_existing=True))
        if event is None or event.status!=OutboxStatus.PUBLISHING or event.locked_by!=delivery.lease:
            db.rollback()
            return False
        timestamp=now()
        if published:
            event.status=OutboxStatus.PUBLISHED
            event.published_at=timestamp
            event.updated_at=timestamp
            event.last_error=None
            event.locked_at=None
            event.locked_by=None
        else:
            fail_or_retry(db,event,timestamp)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


def publish_batch(db:Session,publisher:Callable[[UUID,UUID],None])->int:
    """A crash after sending may duplicate a message; analysis claim is idempotent."""
    published=0
    for delivery in claim_events(db):
        try:
            publisher(delivery.analysis_id,delivery.event_id)
        except Exception:
            settle(db,delivery,published=False)
        else:
            published+=int(settle(db,delivery,published=True))
    return published


def recover_leases(db:Session)->int:
    try:
        timestamp=now()
        rows=db.scalars(select(OutboxEvent).where(OutboxEvent.status==OutboxStatus.PUBLISHING,
            OutboxEvent.locked_at<=timestamp-timedelta(seconds=OUTBOX_LOCK_TIMEOUT_SECONDS))
            .limit(OUTBOX_BATCH_SIZE).with_for_update(skip_locked=True)).all()
        for event in rows:
            fail_or_retry(db,event,timestamp)
        db.commit()
        return len(rows)
    except Exception:
        db.rollback()
        raise
