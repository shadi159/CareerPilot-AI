"""Local Celery worker. Broker messages contain only the analysis UUID."""
from uuid import UUID
from celery import Celery
from app.core.config import settings
from app.core.constants import ANALYSIS_PROCESSING_TIMEOUT_SECONDS
from app.core.database import SessionLocal
from app.services.analysis_service import process_analysis

celery_app=Celery("careerpilot",broker=settings.CELERY_BROKER_URL)
celery_app.conf.update(
    task_serializer="json",accept_content=["json"],task_ignore_result=True,
    task_acks_late=True,task_reject_on_worker_lost=True,worker_prefetch_multiplier=1,
    task_soft_time_limit=ANALYSIS_PROCESSING_TIMEOUT_SECONDS-10,
    task_time_limit=ANALYSIS_PROCESSING_TIMEOUT_SECONDS,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"visibility_timeout":ANALYSIS_PROCESSING_TIMEOUT_SECONDS+60},
    timezone="UTC",enable_utc=True,
)


@celery_app.task(name="resume.analysis.process")
def process_resume_task(analysis_id:str):
    """A duplicate or deleted analysis is harmless."""
    try:
        identity=UUID(analysis_id)
    except (TypeError, ValueError):
        return False
    with SessionLocal() as db:
        return process_analysis(db,identity)
