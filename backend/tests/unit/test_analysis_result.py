import pytest
from pydantic import ValidationError

from app.schemas.analysis_result import AnalysisResult, Evidence, Skill


def test_default_structured_schema():
    result=AnalysisResult()
    assert result.personal_info.full_name is None and result.skills==[]
    assert AnalysisResult.model_validate_json(result.model_dump_json())==result


def test_explicit_skill_requires_evidence():
    with pytest.raises(ValidationError,match="require a method"):
        Skill(name="Python",normalized_name="python",category="programming_language",source="explicit")


def test_valid_evidence_and_unique_skills():
    e=Evidence(text="Python",page=1,start_offset=8,end_offset=14)
    s=Skill(name="Python",normalized_name="python",category="programming_language",source="explicit",
            extraction_method="rule_based",evidence=[e])
    assert AnalysisResult(skills=[s]).skills[0].confidence is None
    with pytest.raises(ValidationError,match="Duplicate"):
        AnalysisResult(skills=[s,s])


def test_prevent_fabricated_user_confidence():
    with pytest.raises(ValidationError,match="cannot claim"):
        Skill(name="Python",normalized_name="python",category="programming_language",
              source="user_provided",confidence=1.0)


def test_evidence_offsets():
    with pytest.raises(ValidationError,match="span"):
        Evidence(text="Python", start_offset=1,end_offset=2)
