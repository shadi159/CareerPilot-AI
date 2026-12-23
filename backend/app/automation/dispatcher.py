"""Run independently from the worker to keep the outbox recoverable offline."""
import logging
from time import sleep
from app.core.database import SessionLocal
from app.services.outbox_service import publish_batch, recover_leases
from app.services.recovery_service import recover_analyses, cleanup_outbox
from .celery_app import process_resume_task

logger=logging.getLogger(__name__)


def dispatch(analysis_id,event_id):
    process_resume_task.apply_async(args=[str(analysis_id)],task_id=str(event_id),retry=False)


def main():
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            with SessionLocal() as db:
                recover_analyses(db)
                recover_leases(db)
                cleanup_outbox(db)
                publish_batch(db,dispatch)
        except Exception:
            # Exceptions may contain database details; no resume data is logged.
            logger.warning("Dispatcher iteration failed.")
        sleep(2)


if __name__=="__main__":
    main()
