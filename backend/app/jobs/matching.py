"""Explainable job ranking based on confirmed skills; optional local E5 signals."""
from dataclasses import dataclass
import numpy as np
from app.core.enums import SkillReviewStatus
from app.ml.rule_based_extractor import extract_skills
from app.ml.semantic_extractor import default_encoder
from app.schemas.analysis_result import AnalysisResult
from app.services.extraction import ExtractionResult

@dataclass(frozen=True)
class SkillMatch:
    matched: tuple[str, ...]
    missing: tuple[str, ...]
    coverage: float | None

def compare_skills(profile: AnalysisResult, title: str, description: str) -> SkillMatch:
    confirmed = {s.normalized_name for s in profile.skills
                 if s.review_status == SkillReviewStatus.CONFIRMED}
    source = ExtractionResult("docx", f"{title}\n{description}"[:50500], 0)
    mentioned = {s.normalized_name for s in extract_skills(source, ())}
    matched = tuple(sorted(confirmed & mentioned))
    missing = tuple(sorted(mentioned - confirmed))
    return SkillMatch(matched, missing, len(matched)/len(mentioned) if mentioned else None)

def semantic_scores(profile: AnalysisResult, titles: list[str], encoder=None) -> list[float]:
    names = [s.name for s in profile.skills if s.review_status == SkillReviewStatus.CONFIRMED]
    if not names:
        raise ValueError("No confirmed skills")
    if not titles:
        return []
    encoder = encoder or default_encoder()
    # No raw CV, names, personal identifiers, network requests or arbitrary model.
    vectors = np.asarray(encoder.encode([", ".join(names)[:2000]] + titles), dtype=float)
    if vectors.ndim != 2 or vectors.shape[0] != len(titles)+1 or not np.isfinite(vectors).all():
        raise ValueError("Invalid embedding result")
    norms = np.linalg.norm(vectors, axis=1)
    if np.any(norms == 0):
        raise ValueError("Invalid embedding norm")
    values = (vectors[1:] @ vectors[0]) / (norms[1:] * norms[0])
    return np.clip(values, 0, 1).tolist()

def combined_score(coverage: float | None, semantic: float | None = None) -> float | None:
    # An unknown skill list is unscorable, not a perfect or zero match.
    if coverage is None:
        return None
    return round(100*(coverage if semantic is None else 0.8*coverage+0.2*semantic), 2)
