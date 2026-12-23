from unittest.mock import MagicMock
from uuid import uuid4
import pytest
from app.automation import dispatcher,celery_app

def test_dispatch_contains_only_uuid(monkeypatch):
    mock=MagicMock()
    monkeypatch.setattr(dispatcher.process_resume_task,"apply_async",mock)
    analysis,event=uuid4(),uuid4()
    dispatcher.dispatch(analysis,event)
    mock.assert_called_once_with(args=[str(analysis)],task_id=str(event),retry=False)

@pytest.mark.parametrize("failure",[False,True])
def test_polling_iteration(monkeypatch,failure,caplog):
    session=MagicMock()
    monkeypatch.setattr(dispatcher,"SessionLocal",session)
    operations=[MagicMock() for _ in range(4)]
    for key,operation in zip(("recover_analyses","recover_leases","cleanup_outbox","publish_batch"),operations):
        monkeypatch.setattr(dispatcher,key,operation)
    if failure:operations[0].side_effect=RuntimeError("private content")
    def stop(_):
        raise KeyboardInterrupt()
    monkeypatch.setattr(dispatcher,"sleep",stop)
    with pytest.raises(KeyboardInterrupt):
        dispatcher.main()
    operations[0].assert_called_once()
    if failure:
        assert "Dispatcher iteration failed" in caplog.text
        assert "private content" not in caplog.text
    else:
        for operation in operations:operation.assert_called_once()

def test_valid_worker_calls_service(monkeypatch):
    session=MagicMock()
    service=MagicMock(return_value=True)
    monkeypatch.setattr(celery_app,"SessionLocal",session)
    monkeypatch.setattr(celery_app,"process_analysis",service)
    identity=uuid4()
    assert celery_app.process_resume_task.run(str(identity))
    assert service.call_args.args[1]==identity
