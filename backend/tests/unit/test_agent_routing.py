import json
import pytest
from app.agents.router import rules, local_plan, Plan

@pytest.mark.parametrize("message,intent,region,workplace",[
    ("Find relevant jobs in Northern Israel","matches","north_israel",None),
    ("חפש משרות היברידיות בצפון","jobs","north_israel","hybrid"),
    ("איזה קורס כדאי לי ללמוד","learning",None,None),
    ("Find remote jobs","jobs",None,"remote"),
    ("Hello","help",None,None),
])
def test_intent(message,intent,region,workplace):
    result=rules(message)
    assert (result.intent,result.region,result.workplace)==(intent,region,workplace)

def test_plan_rejects_arbitrary_tool():
    with pytest.raises(ValueError):
        Plan.model_validate({"intent":"exec","cmd":"anything"})

def test_local_classifier_uses_fixed_loopback_and_keeps_explicit_filter(monkeypatch):
    from app.agents import router
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self,size):
            assert size==65537
            return json.dumps({"done":True,"response":'{"intent":"jobs"}'}).encode()
    class Opener:
        def open(self,req,timeout):
            assert req.full_url=="http://127.0.0.1:11434/api/generate"
            assert json.loads(req.data)["model"]=="qwen2.5:3b"
            assert timeout==20
            return Response()
    monkeypatch.setattr(router,"build_opener",lambda *args:Opener())
    assert local_plan("jobs in north").region=="north_israel"

def test_explicit_topic_and_junior_filter():
    p=rules("Find relevant Junior Python jobs in Northern Israel")
    assert p.query=="Python" and p.junior and p.region=="north_israel"
    assert rules("Update my CV").intent=="profile"
