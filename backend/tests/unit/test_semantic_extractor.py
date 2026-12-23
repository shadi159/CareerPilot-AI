import numpy as np
from app.ml.semantic_extractor import (
    DESCRIPTIONS, candidates, infer_skills, best_matches, similarities,
)
from app.ml.section_detector import detect_sections
from app.services.extraction import ExtractionResult

class Encoder:
    model_id="test"
    revision="test"
    def encode(self,texts):
        rows=[]
        anchors=[d for ds in DESCRIPTIONS.values() for d in ds]
        for phrase in texts:
            i=anchors.index(phrase)//2 if phrase in anchors else 0
            rows.append(np.eye(len(DESCRIPTIONS))[i])
        return np.array(rows)

def test_semantic_candidate_and_evidence():
    text="Projects\nBuilt HTTP routes returning JSON objects.\nNot built anything.\n"
    result=ExtractionResult("docx",text,0)
    sections=detect_sections(text)
    assert len(list(candidates(result,sections)))==1
    skills=infer_skills(result,sections,[],Encoder(),threshold=.9,margin=.04)
    assert len(skills)==1
    skill=skills[0]
    assert skill.source=="inferred" and skill.confidence is None
    ev=skill.evidence[0]
    assert text[ev.start_offset:ev.end_offset]==ev.text
    assert not infer_skills(result,sections,skills,Encoder(),threshold=.9,margin=.04)

def test_match_threshold_and_margin():
    assert list(best_matches(np.array([[.95,.94,.1,.1,.1,.1],[.5,.2,.1,.1,.1,.1]]),.9,.04))==[None,None]

def test_bad_embeddings():
    import pytest
    class Invalid(Encoder):
        def encode(self,texts): return np.zeros((len(texts),2))
    with pytest.raises(ValueError,match="zero"):
        similarities(Invalid(),["some text"])
