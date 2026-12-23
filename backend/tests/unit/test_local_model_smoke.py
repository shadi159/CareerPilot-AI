"""Opt-in local real-model test (no test downloads)."""
import os
import pytest
from app.services.extraction import ExtractionResult
from app.ml.hybrid_analyzer import analyze_document

@pytest.mark.skipif(os.environ.get("RUN_LOCAL_MODEL_TESTS") != "1",
                    reason="Requires pre-provisioned pinned E5 weights")
def test_real_offline_bilingual_model():
    text=("Jane Example\nSkills: Python\nProjects\n"
          "Built web endpoints that accept GET and POST and exchange JSON.\n"
          "כתבתי בדיקות אוטומטיות מבודדות לפונקציות ושיטות בודדות")
    lang,result=analyze_document(ExtractionResult("docx",text,0))
    assert lang=="mixed"
    actual={skill.normalized_name:skill.source for skill in result.skills}
    assert actual=={"python":"explicit","rest_api":"inferred","unit_testing":"inferred"}
    assert all(skill.confidence is None for skill in result.skills)
