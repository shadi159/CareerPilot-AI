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
