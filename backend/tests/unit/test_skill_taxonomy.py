import pytest
from app.ml.skill_taxonomy import ALIASES, SKILLS, SkillCategory, SkillDefinition, build_alias_index
from app.ml.text_preprocessor import normalize_text


def test_unique_skills_and_aliases():
    assert len({item.normalized_name for item in SKILLS})==len(SKILLS)
    assert len(SKILLS)>70
    for alias, name in [("פייתון","python"),("ReactJS","react"),("C++","c++"),("Postgres","postgresql"),("למידת מכונה","machine_learning")]:
        assert ALIASES[normalize_text(alias).text].normalized_name==name


def test_conflicting_aliases_rejected():
    a=SkillDefinition("Alpha","alpha",SkillCategory.TOOLS,("same",))
    b=SkillDefinition("Beta","beta",SkillCategory.TOOLS,("same",))
    with pytest.raises(ValueError,match="Duplicate"):
        build_alias_index((a,b))

def test_project_stack_and_applied_ml_terms():
    from app.ml.rule_based_extractor import extract_skills
    from app.ml.section_detector import detect_sections
    from app.services.extraction import ExtractionResult
    text="Skills: Vite, IoT, KerasCV, Sentiment Analysis, Graph Theory, Linear Algebra, Clustering, Stable Diffusion, Mixed Precision, XLA, N-grams, Feature Selection"
    result=ExtractionResult("docx",text,0)
    keys={s.normalized_name for s in extract_skills(result,detect_sections(text))}
    assert keys=={"vite","iot","kerascv","sentiment_analysis","graph_theory","linear_algebra","clustering","stable_diffusion","mixed_precision","xla","n_grams","feature_selection"}
