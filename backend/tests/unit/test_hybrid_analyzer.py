import numpy as np
import pytest
from app.ml.hybrid_analyzer import analyze_document, InferenceError, UnsupportedLanguageError
from app.ml.semantic_extractor import DESCRIPTIONS
from app.services.extraction import ExtractionResult

class Encoder:
    model_id="test-encoder"
    revision="test-revision"
    def encode(self,texts):
        anchors=[phrase for descriptions in DESCRIPTIONS.values() for phrase in descriptions]
        return np.array([np.eye(len(DESCRIPTIONS))[anchors.index(t)//2 if t in anchors else 0] for t in texts])

def test_profile_includes_explicit_and_inferred_with_original_evidence():
    text="Jane Example\nSkills: Python\nProjects\nBuilt HTTP routes returning JSON objects.\n"
    language,result=analyze_document(ExtractionResult("docx",text,0),Encoder())
    assert language=="en"
    assert {s.normalized_name:s.source for s in result.skills}=={"python":"explicit","rest_api":"inferred"}
    assert result.analysis_metadata.model_id=="test-encoder"
    assert result.quality.statistics.inferred_skills_count==1

def test_unsupported_and_model_errors():
    with pytest.raises(UnsupportedLanguageError):
        analyze_document(ExtractionResult("docx","مرحبا بالعالم",0),Encoder())
    class Broken(Encoder):
        def encode(self,texts):
            raise RuntimeError("private failure")
    with pytest.raises(InferenceError,match="Local semantic inference failed"):
        analyze_document(ExtractionResult("docx","Projects\nBuilt an application to help people.",0),Broken())
