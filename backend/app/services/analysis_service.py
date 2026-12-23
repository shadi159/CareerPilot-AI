"""Transactional analysis requests and an idempotent worker lifecycle."""
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, undefer

from app.core.constants import (
    MAX_ANALYSES_PER_RESUME, ANALYSIS_PROCESSING_TIMEOUT_SECONDS,
    ANALYSIS_PENDING_TIMEOUT_SECONDS,
)
from app.core.enums import (
    AggregateType, AnalysisErrorCode, AnalysisStatus, OutboxEventType,
)
from app.models import Resume, ResumeAnalysis, ResumeProfile, OutboxEvent, User
from app.services.extraction import extract_document, ExtractionError
from app.ml.hybrid_analyzer import analyze_document, InferenceError, UnsupportedLanguageError
from app.ml.semantic_extractor import ModelLoadingError


class AnalysisNotFound(Exception): pass
class AnalysisConflict(Exception): pass


def now():
    return datetime.now(timezone.utc)


def request_analysis(db: Session, user_id: UUID, resume_id: UUID) -> ResumeAnalysis:
    """Serialize requests on the parent; the request and outbox event commit together."""
    try:
        resume = db.scalar(select(Resume.id).where(Resume.id==resume_id, Resume.user_id==user_id)
                           .with_for_update())
        if resume is None:
            raise AnalysisNotFound()
        if db.scalar(select(ResumeAnalysis.id).where(
            ResumeAnalysis.resume_id==resume_id,
            ResumeAnalysis.status.in_([AnalysisStatus.PENDING, AnalysisStatus.PROCESSING])
        )) is not None:
            raise AnalysisConflict("An analysis is already active.")
        count = db.scalar(select(func.count()).select_from(ResumeAnalysis)
                          .where(ResumeAnalysis.resume_id==resume_id))
        if count >= MAX_ANALYSES_PER_RESUME:
            raise AnalysisConflict("Maximum number of analyses reached.")
        analysis = ResumeAnalysis(id=uuid4(),resume_id=resume_id,status=AnalysisStatus.PENDING)
        db.add(analysis)
        db.flush()
        db.add(OutboxEvent(event_type=OutboxEventType.RESUME_ANALYSIS_REQUESTED,
                           aggregate_type=AggregateType.RESUME_ANALYSIS,
                           aggregate_id=analysis.id,payload={"analysis_id":str(analysis.id)}))
        db.commit()
        return analysis
    except Exception:
        db.rollback()
        raise


def list_analyses(db: Session, user_id: UUID, resume_id: UUID):
    if db.scalar(select(Resume.id).where(Resume.id==resume_id,Resume.user_id==user_id)) is None:
        raise AnalysisNotFound()
    return list(db.scalars(select(ResumeAnalysis).where(ResumeAnalysis.resume_id==resume_id)
             .order_by(ResumeAnalysis.created_at.desc(),ResumeAnalysis.id.desc())).all())


def owned_analysis(db: Session,user_id:UUID,analysis_id:UUID,*,details=False,lock=False):
    stmt=select(ResumeAnalysis).join(Resume,Resume.id==ResumeAnalysis.resume_id).where(
        ResumeAnalysis.id==analysis_id,Resume.user_id==user_id)
    if details:
        stmt=stmt.options(undefer(ResumeAnalysis.extracted_text),undefer(ResumeAnalysis.analysis_result))
    if lock:
        stmt=stmt.with_for_update(of=ResumeAnalysis)
    analysis=db.scalar(stmt)
    if analysis is None: raise AnalysisNotFound()
    return analysis


@dataclass(frozen=True)
class Claim:
    analysis_id: UUID
    started_at: datetime
    document_type: str
    content: bytes


_ERROR_MESSAGES={
    AnalysisErrorCode.NO_EXTRACTABLE_TEXT:"No extractable text was found.",
    AnalysisErrorCode.UNSUPPORTED_LANGUAGE:"Only Hebrew and English are supported.",
    AnalysisErrorCode.TEXT_EXTRACTION_FAILED:"Text extraction failed.",
    AnalysisErrorCode.TEXT_LIMIT_EXCEEDED:"The document exceeds extraction limits.",
    AnalysisErrorCode.MODEL_LOADING_FAILED:"The local model could not be loaded.",
    AnalysisErrorCode.MODEL_INFERENCE_FAILED:"Local model inference failed.",
    AnalysisErrorCode.ANALYSIS_TIMEOUT:"Analysis processing timed out.",
    AnalysisErrorCode.QUEUE_TIMEOUT:"Analysis was not started within the queue timeout.",
    AnalysisErrorCode.TASK_DISPATCH_FAILED:"The analysis task could not be dispatched.",
    AnalysisErrorCode.USER_INACTIVE:"The resume owner is inactive.",
    AnalysisErrorCode.INTERNAL_ERROR:"The analysis could not be completed.",
}


def mark_failed(analysis:ResumeAnalysis,code:AnalysisErrorCode,at:datetime):
    analysis.status=AnalysisStatus.FAILED
    analysis.updated_at=at
    analysis.completed_at=at
    analysis.error_code=code
    analysis.error_message=_ERROR_MESSAGES[code]
    if analysis.started_at is not None:
        analysis.processing_time_ms=max(0,int((at-analysis.started_at).total_seconds()*1000))


def claim_analysis(db:Session,analysis_id:UUID)->Claim|None:
    try:
        row=db.execute(select(ResumeAnalysis,Resume,User.is_active)
            .join(Resume,Resume.id==ResumeAnalysis.resume_id)
            .join(User,User.id==Resume.user_id)
            .options(undefer(Resume.file_content))
            .where(ResumeAnalysis.id==analysis_id).with_for_update(of=ResumeAnalysis)).one_or_none()
        if row is None or row[0].status!=AnalysisStatus.PENDING:
            db.rollback()
            return None
        analysis,resume,active=row
        timestamp=now()
        if not active:
            mark_failed(analysis,AnalysisErrorCode.USER_INACTIVE,timestamp)
            db.commit()
            return None
        if (timestamp-analysis.created_at).total_seconds()>=ANALYSIS_PENDING_TIMEOUT_SECONDS:
            mark_failed(analysis,AnalysisErrorCode.QUEUE_TIMEOUT,timestamp)
            db.commit()
            return None
        analysis.status=AnalysisStatus.PROCESSING
        analysis.started_at=timestamp
        analysis.updated_at=timestamp
        claim=Claim(analysis.id,timestamp,resume.file_extension,resume.file_content)
        db.commit()
        return claim
    except Exception:
        db.rollback()
        raise


def finish_analysis(db:Session,claim:Claim,*,extracted=None,language=None,result=None,
                    failure:AnalysisErrorCode|None=None)->bool:
    """Ignore obsolete deliveries, and never overwrite recovered/terminal analyses."""
    try:
        analysis=db.scalar(select(ResumeAnalysis).where(ResumeAnalysis.id==claim.analysis_id)
                           .with_for_update().execution_options(populate_existing=True))
        if analysis is None or analysis.status!=AnalysisStatus.PROCESSING or analysis.started_at!=claim.started_at:
            db.rollback()
            return False
        timestamp=now()
        active=db.scalar(select(User.is_active).join(Resume,Resume.user_id==User.id).where(Resume.id==analysis.resume_id))
        if active is not True:
            failure=AnalysisErrorCode.USER_INACTIVE
        if (timestamp-claim.started_at).total_seconds()>=ANALYSIS_PROCESSING_TIMEOUT_SECONDS:
            failure=AnalysisErrorCode.ANALYSIS_TIMEOUT
        if failure:
            mark_failed(analysis,failure,timestamp)
        else:
            # No broker or model receives this data; persist only against the locked analysis.
            analysis.status=AnalysisStatus.COMPLETED
            analysis.extracted_text=extracted.text
            analysis.detected_language=language
            analysis.analysis_result=result.model_dump(mode="json")
            analysis.model_name=result.analysis_metadata.model_id
            analysis.model_revision=result.analysis_metadata.model_revision
            analysis.completed_at=timestamp
            analysis.updated_at=timestamp
            analysis.processing_time_ms=max(0,int((timestamp-claim.started_at).total_seconds()*1000))
            db.add(ResumeProfile(analysis_id=analysis.id,profile_data=result.model_dump(mode="json")))
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


def process_analysis(db:Session,analysis_id:UUID,encoder=None)->bool:
    """Do CPU work without keeping a transaction open; store sanitized failure codes."""
    claim=claim_analysis(db,analysis_id)
    if claim is None:
        return False
    try:
        extracted=extract_document(claim.content,claim.document_type)
        language,result=analyze_document(extracted,encoder)
    except ExtractionError as exc:
        failure=exc.code
    except UnsupportedLanguageError:
        failure=AnalysisErrorCode.UNSUPPORTED_LANGUAGE
    except ModelLoadingError:
        failure=AnalysisErrorCode.MODEL_LOADING_FAILED
    except InferenceError:
        failure=AnalysisErrorCode.MODEL_INFERENCE_FAILED
    except Exception:
        failure=AnalysisErrorCode.INTERNAL_ERROR
    else:
        try:
            return finish_analysis(db,claim,extracted=extracted,language=language,result=result)
        except Exception:
            # The transaction was rolled back; never emit raw result JSON in task logs.
            failure=AnalysisErrorCode.INTERNAL_ERROR
    return finish_analysis(db,claim,failure=failure)
