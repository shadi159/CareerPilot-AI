"""Offline semantic skill suggestions, scored against bilingual descriptions.

Cosine similarity is not a calibrated probability and is never reported as confidence.
"""
from dataclasses import dataclass
from functools import lru_cache
import re
from typing import Protocol
import numpy as np

from app.core.enums import ExtractionMethod, SkillSource
from app.schemas.analysis_result import Skill
from app.services.extraction import ExtractionResult
from .rule_based_extractor import evidence_for
from .section_detector import Section
from .skill_taxonomy import SKILLS

MINILM = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
E5 = "intfloat/multilingual-e5-small"
REVISIONS = {
    MINILM: "e8f8c211226b894fcb81acc59f3b34ba3efd5f42",
    E5: "614241f622f53c4eeff9890bdc4f31cfecc418b3",
}
# Deliberately limited to transferable concepts with actionable evidence.
DESCRIPTIONS = {
    "rest_api": ("Implemented HTTP endpoints for clients to send and retrieve JSON resources.",
                 "בניית נקודות קצה להעברת ושליפת משאבי JSON באמצעות בקשות HTTP"),
    "unit_testing": ("Wrote isolated automated tests checking individual functions and methods.",
                     "כתבתי בדיקות אוטומטיות מבודדות לפונקציות ושיטות בודדות"),
    "data_analysis": ("Explored datasets, identified patterns and summarized findings.",
                      "חקירת מערכי נתונים, זיהוי דפוסים וסיכום ממצאים"),
    "teamwork": ("Collaborated with teammates to complete a shared software project.",
                 "שיתוף פעולה עם חברי הצוות להשלמת פרויקט משותף"),
    "authentication": ("Implemented login and identity verification for application users.",
                       "מימוש התחברות ואימות זהות המשתמשים באפליקציה"),
    "ci_cd": ("Automated the build, test and release pipeline on code pushes.",
              "אוטומציה של תהליך בנייה, בדיקות והפצה בעת העלאת קוד"),
}
_CANDIDATE_SECTIONS = {"experience", "projects", "volunteering", "professional_summary"}
_NEGATED = re.compile(r"\b(?:not|no|never|without|learning|interested in|plan to|want to)\b|(?:ללא|מעוניין|לא\s|מתכנן)", re.I)
_ACTION = re.compile(r"\b(?:built|developed|implemented|created|designed|wrote|automated|collaborated|worked|explored|analyzed|tested|verified|integrated|maintained)\b|(?:פיתחתי|בניתי|מימשתי|כתבתי|ביצעתי|ניתחתי|שיתפתי|יצרתי|הטמעתי|עבדתי|בדקתי)", re.I)


class ModelLoadingError(RuntimeError):
    """Pinned offline model could not be loaded."""


class Encoder(Protocol):
    model_id: str
    revision: str
    def encode(self, texts: list[str]) -> np.ndarray: ...


@dataclass
class LocalEncoder:
    model_id: str
    revision: str

    def encode(self, texts: list[str]) -> np.ndarray:
        try:
            model = _load_model(self.model_id, self.revision)
        except Exception as exc:
            raise ModelLoadingError("Local model loading failed.") from exc
        prepared = [f"query: {text}" if self.model_id == E5 else text for text in texts]
        return model.encode(prepared, normalize_embeddings=True, convert_to_numpy=True,
                            batch_size=16, show_progress_bar=False)


@lru_cache(maxsize=2)
def _load_model(model_id: str, revision: str):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(model_id, revision=revision, device="cpu",
                               local_files_only=True, trust_remote_code=False)


def similarities(encoder: Encoder, texts: list[str]) -> np.ndarray:
    anchors = [d for descriptions in DESCRIPTIONS.values() for d in descriptions]
    values = np.asarray(encoder.encode(anchors + texts), dtype=float)
    if values.ndim != 2 or values.shape[0] != len(anchors) + len(texts) or not np.isfinite(values).all():
        raise ValueError("Invalid embedding output.")
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    if np.any(norms == 0):
        raise ValueError("Invalid zero embedding.")
    values /= norms
    return (values[len(anchors):] @ values[:len(anchors)].T).reshape(
        len(texts), len(DESCRIPTIONS), 2).max(axis=2)


def best_matches(scores: np.ndarray, threshold: float, margin: float):
    keys = list(DESCRIPTIONS)
    for row in scores:
        order = np.argsort(row)[::-1]
        first, second = order[:2]
        yield keys[first] if row[first] >= threshold and row[first] - row[second] >= margin else None


def candidates(result: ExtractionResult, sections: tuple[Section, ...]):
    for section in sections:
        if section.type not in _CANDIDATE_SECTIONS:
            continue
        cursor = section.content_start_offset
        for raw in result.text[cursor:section.end_offset].splitlines(keepends=True):
            phrase = raw.strip(" \t\r\n•*-")
            start = cursor + raw.find(phrase) if phrase else cursor
            end = start + len(phrase)
            cursor += len(raw)
            if not 15 <= len(phrase) <= 400 or _NEGATED.search(phrase) or not _ACTION.search(phrase):
                continue
            if result.pages and result.get_page_for_span(start,end) is None:
                continue
            yield phrase, start, end


def infer_skills(result: ExtractionResult, sections: tuple[Section, ...],
                 explicit: list[Skill], encoder: Encoder, *, threshold: float,
                 margin: float) -> list[Skill]:
    if not 0 <= threshold <= 1 or not 0 <= margin <= 1:
        raise ValueError("Invalid semantic thresholds.")
    phrases = list(candidates(result, sections))[:200]
    if not phrases:
        return []
    scores = similarities(encoder, [p[0] for p in phrases])
    found = {skill.normalized_name for skill in explicit}
    definitions = {d.normalized_name: d for d in SKILLS}
    inferred = []
    for (_, start, end), key in zip(phrases, best_matches(scores, threshold, margin)):
        if key is None or key in found:
            continue
        found.add(key)
        skill = definitions[key]
        inferred.append(Skill(name=skill.name,normalized_name=key,category=skill.category,
                             extraction_method=ExtractionMethod.DEEP_LEARNING,source=SkillSource.INFERRED,
                             evidence=[evidence_for(result,sections,start,end)]))
    return inferred


MODEL_ID = E5
MODEL_REVISION = REVISIONS[MODEL_ID]
# Selected conservatively with the synthetic development/holdout benchmark.
SEMANTIC_THRESHOLD = 0.90
SEMANTIC_MARGIN = 0.04


def default_encoder() -> LocalEncoder:
    return LocalEncoder(MODEL_ID, MODEL_REVISION)
