from app.jobs.learning import CATALOG, recommend
from app.jobs.matching import SkillMatch
from app.ml.skill_taxonomy import SKILLS

def test_catalog_consistent_with_taxonomy():
    valid={s.normalized_name for s in SKILLS}
    assert all(set(r.skills)<=valid and r.url.startswith("https://") for r in CATALOG)

def test_recommendations_cover_only_gaps_and_no_duplicates():
    recs,uncovered=recommend(SkillMatch(("python",),("react","javascript","sql","haskell"),0.2))
    assert len(recs[0][1])==2
    covered=[skill for _,skills in recs for skill in skills]
    assert sorted(covered)==["javascript","react","sql"]
    assert uncovered==["haskell"]
    assert len({r.url for r,_ in recs})==len(recs)

def test_empty_gaps():
    assert recommend(SkillMatch((),(),None))==([],[])
