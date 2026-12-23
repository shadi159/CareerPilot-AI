"""Recover interrupted analyses and prune outbox history without a live broker."""
from datetime import timedelta
from sqlalchemy import delete, select, exists
from sqlalchemy.orm import Session
from app.core.constants import (
    ANALYSIS_PENDING_TIMEOUT_SECONDS, ANALYSIS_PROCESSING_TIMEOUT_SECONDS,
    OUTBOX_BATCH_SIZE, OUTBOX_PUBLISHED_RETENTION_DAYS,
)
from app.core.enums import AnalysisStatus, AnalysisErrorCode, OutboxStatus
from app.models import ResumeAnalysis, OutboxEvent
from .analysis_service import mark_failed,now


def recover_analyses(db:Session)->int:
    """Fail expired work; a late task can never overwrite the terminal result."""
    try:
        timestamp=now()
        count=0
        for status,field,seconds,error in (
            (AnalysisStatus.PENDING,ResumeAnalysis.created_at,ANALYSIS_PENDING_TIMEOUT_SECONDS,AnalysisErrorCode.QUEUE_TIMEOUT),
            (AnalysisStatus.PROCESSING,ResumeAnalysis.started_at,ANALYSIS_PROCESSING_TIMEOUT_SECONDS,AnalysisErrorCode.ANALYSIS_TIMEOUT),
        ):
            rows=db.scalars(select(ResumeAnalysis).where(ResumeAnalysis.status==status,
                field<=timestamp-timedelta(seconds=seconds)).order_by(field)
                .limit(OUTBOX_BATCH_SIZE).with_for_update(skip_locked=True)).all()
            for analysis in rows:
                mark_failed(analysis,error,timestamp)
                analysis.updated_at=timestamp
                count+=1
        db.commit()
        return count
    except Exception:
        db.rollback()
        raise


def cleanup_outbox(db:Session)->int:
    """Remove events for deleted analyses, and old delivered/failed events."""
    try:
        cutoff=now()-timedelta(days=OUTBOX_PUBLISHED_RETENTION_DAYS)
        rows=db.scalars(select(OutboxEvent.id).where(
            (~exists(select(ResumeAnalysis.id).where(ResumeAnalysis.id==OutboxEvent.aggregate_id))) |
            ((OutboxEvent.status.in_([OutboxStatus.PUBLISHED,OutboxStatus.FAILED])) &
             (OutboxEvent.updated_at<=cutoff))
        ).limit(OUTBOX_BATCH_SIZE).with_for_update(skip_locked=True)).all()
        if rows:
            db.execute(delete(OutboxEvent).where(OutboxEvent.id.in_(rows)))
        db.commit()
        return len(rows)
    except Exception:
        db.rollback()
        raise
