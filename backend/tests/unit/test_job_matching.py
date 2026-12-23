import numpy as np
import pytest
from app.jobs.matching import compare_skills, combined_score, semantic_scores
from app.schemas.analysis_result import AnalysisResult, Skill

def profile():
    return AnalysisResult(skills=[
        Skill(name="Python",normalized_name="python",category="programming_language",source="user_provided",review_status="confirmed"),
        Skill(name="React",normalized_name="react",category="framework",source="user_provided",review_status="unreviewed"),
        Skill(name="SQL",normalized_name="sql",category="programming_language",source="user_provided",review_status="rejected"),
    ])

def test_only_confirmed_skills_count():
    result=compare_skills(profile(),"Developer","Python React SQL")
    assert result.matched == ("python",)
    assert result.missing == ("react","sql")
    assert result.coverage == pytest.approx(1/3)

def test_unknown_is_not_perfect_match():
    assert compare_skills(profile(),"Engineer","No specific technology").coverage is None
    assert combined_score(None,0.9) is None
    assert combined_score(0.5,0.9) == 58
    assert combined_score(1.0) == 100

def test_bilingual_alias_and_boundaries():
    result=compare_skills(profile(),"מפתח","פייתון ו JavaScript, not Pythonic")
    assert result.matched == ("python",)
    assert result.missing == ("javascript",)

class Encoder:
    def encode(self,texts):
        assert texts[0] == "Python"
        return np.array([[1,0],[1,0],[0,1]])

def test_semantic_signal():
    assert semantic_scores(profile(),["Python","Java"],Encoder()) == [1,0]

def test_semantic_bad_vectors():
    class Bad:
        def encode(self,texts):
            return np.array([[0,0]]*len(texts))
    with pytest.raises(ValueError):
        semantic_scores(profile(),["Python"],Bad())

def test_semantic_input_validation():
    assert semantic_scores(profile(),[],Encoder())==[]
    with pytest.raises(ValueError):semantic_scores(AnalysisResult(),["Python"],Encoder())
    class Bad:
        def encode(self,texts):return np.array([[1,0]])
    with pytest.raises(ValueError):semantic_scores(profile(),["Python"],Bad())
