from app.automation.celery_app import celery_app,process_resume_task
from app.core.constants import ANALYSIS_PROCESSING_TIMEOUT_SECONDS

def test_broker_contract():
    assert celery_app.conf.task_serializer=="json"
    assert celery_app.conf.accept_content==["json"]
    assert celery_app.conf.task_ignore_result
    assert celery_app.conf.task_acks_late
    assert celery_app.conf.task_time_limit==ANALYSIS_PROCESSING_TIMEOUT_SECONDS
    assert not process_resume_task.run("invalid-id")
