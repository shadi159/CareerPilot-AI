"""Assemble a bounded, evidence-backed profile using local NLP and embeddings."""
from app.core.constants import MAX_SKILLS_PER_PROFILE
from app.core.enums import DetectedLanguage, ExtractionMethod
from app.schemas.analysis_result import (
    AnalysisMetadata, AnalysisResult, Quality, SectionResult, Statistics,
)
from app.services.extraction import ExtractionResult
from .language_detector import detect_language
from .rule_based_extractor import (
    extract_certifications, extract_education, extract_experience,
    extract_languages, extract_personal_info, extract_projects, extract_skills,
    extract_summary,
)
from .section_detector import detect_sections
from .semantic_extractor import (
    Encoder, SEMANTIC_MARGIN, SEMANTIC_THRESHOLD, default_encoder, infer_skills, candidates, ModelLoadingError,
)
from .skill_taxonomy import TAXONOMY_VERSION


class UnsupportedLanguageError(ValueError):
    """Document is not recognizably Hebrew or English."""


class InferenceError(RuntimeError):
    """Local model cannot produce valid results."""


def analyze_document(extraction: ExtractionResult, encoder: Encoder | None = None):
    language = detect_language(extraction.text)
    if language == DetectedLanguage.UNKNOWN:
        raise UnsupportedLanguageError("Document language is unsupported.")
    sections = detect_sections(extraction.text)
    explicit = extract_skills(extraction, sections)
    semantic_attempted = next(candidates(extraction, sections), None) is not None
    inferred = []
    if semantic_attempted:
        encoder = encoder or default_encoder()
        try:
            inferred = infer_skills(extraction, sections, explicit, encoder,
                                    threshold=SEMANTIC_THRESHOLD, margin=SEMANTIC_MARGIN)
        except ModelLoadingError:
            raise
        except Exception as exc:
            raise InferenceError("Local semantic inference failed.") from exc
    inferred = inferred[:max(0, MAX_SKILLS_PER_PROFILE-len(explicit))]
    warnings = list(dict.fromkeys(w.code for w in extraction.warnings))
    missing = [kind for kind in ("skills","education","experience","projects")
               if not any(s.type == kind for s in sections)]
    if not explicit and not inferred:
        warnings.append("NO_SKILLS_DETECTED")
    result = AnalysisResult(
        personal_info=extract_personal_info(extraction.text,sections),
        professional_summary=extract_summary(extraction,sections),
        skills=explicit+inferred,
        education=extract_education(extraction,sections),
        experience=extract_experience(extraction,sections),
        projects=extract_projects(extraction,sections),
        languages=extract_languages(extraction,sections),
        certifications=extract_certifications(extraction,sections),
        sections=[SectionResult(type=s.type,original_heading=s.original_heading,
                               start_offset=s.start_offset,end_offset=s.end_offset) for s in sections[:500]],
        quality=Quality(warnings=warnings[:100], missing_sections=missing,
                        statistics=Statistics(character_count=extraction.character_count,
                            word_count=extraction.word_count,sections_detected=len(sections),
                            explicit_skills_count=len(explicit),inferred_skills_count=len(inferred))),
        analysis_metadata=AnalysisMetadata(
            extraction_method=ExtractionMethod.HYBRID if semantic_attempted else ExtractionMethod.RULE_BASED,
            taxonomy_version=TAXONOMY_VERSION,
            model_id=encoder.model_id if semantic_attempted else None,
            model_revision=encoder.revision if semantic_attempted else None),
    )
    for entries in (result.skills,result.education,result.experience,result.projects,
                    result.languages,result.certifications):
        for entry in entries:
            for ev in entry.evidence:
                if extraction.text[ev.start_offset:ev.end_offset] != ev.text:
                    raise ValueError("Evidence does not match source.")
                page = extraction.get_page_for_span(ev.start_offset,ev.end_offset)
                if extraction.pages and (page is None or page.page_number != ev.page):
                    raise ValueError("Evidence page does not match source.")
    return language, result
