from datetime import datetime, timedelta, timezone
import json
import pytest
from app.jobs.lead_sources import SOURCES, VerifiedLead, load_leads, canonical_url
from app.jobs.learning import recommend
from app.jobs.matching import SkillMatch

def example(**changes):
    return dict(source="linkedin",company="Example",title="Junior Python Developer",
                location="Haifa",workplace="hybrid",description="Python and Make.com",
                official_url="https://careers.example.com/jobs/123?job=123",
                published_at=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat()) | changes

def test_catalog():
    assert {"linkedin","hiremetech","alljobs","nvidia","google","microsoft"} <= {s.key for s in SOURCES}
    assert all(s.url.startswith("https://") for s in SOURCES)

def test_canonical_identity():
    a=VerifiedLead.model_validate(example())
    b=VerifiedLead.model_validate(example(source="alljobs",official_url="https://CAREERS.EXAMPLE.COM/jobs/123?job=123#tracking"))
    assert a.posting().external_id == b.posting().external_id
    assert canonical_url(b.official_url)==a.official_url

@pytest.mark.parametrize("changes",[
    {"source":"fake"},{"official_url":"http://example.com/jobs/123"},
    {"official_url":"https://www.linkedin.com/jobs/view/123"},
    {"official_url":"https://www.alljobs.co.il/job/123"},
    {"official_url":"https://hiremetech.com/jobs/123"},
    {"official_url":"https://u:p@example.com/job"},
    {"published_at":"2050-01-01T00:00:00Z"},
    {"published_at":"2026-12-23T00:00:00"},
    {"official_url":"https://127.0.0.1/job"},{"official_url":"https://test.local/job"},
    {"workplace":"telepathy"},{"description":"  "},{"description":"<script>hidden</script>"},{"unrecognized":True},
])
def test_reject_invalid(changes):
    with pytest.raises(ValueError):
        VerifiedLead.model_validate(example(**changes))

def test_import_schema(tmp_path):
    path=tmp_path/"leads.json"
    path.write_text(json.dumps([example()]))
    assert len(load_leads(path))==1
    path.write_text(json.dumps([example(),example(source="google")]))
    with pytest.raises(ValueError):
        load_leads(path)
    path.write_bytes(b" "* (2*1024*1024+1))
    with pytest.raises(ValueError):
        load_leads(path)

def test_automation_courses():
    recommendations,missing=recommend(SkillMatch((),("ai_agents","mcp","rag","make_automation","webhooks"),None))
    assert not missing
    assert any(r.provider=="Make Academy" for r,_ in recommendations)
    assert any(r.provider=="Hugging Face" for r,_ in recommendations)
