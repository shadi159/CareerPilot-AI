"""Human-in-the-loop profile edits never change the original analysis."""
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.orm import Session,undefer
from app.core.enums import AnalysisStatus,ProfileReviewStatus,SkillSource,SkillReviewStatus
from app.models import ResumeProfile
from app.schemas.analysis_result import AnalysisResult
from .analysis_service import owned_analysis, AnalysisConflict, AnalysisNotFound, now


def _profile(db:Session,user_id:UUID,analysis_id:UUID,*,lock=False):
    analysis=owned_analysis(db,user_id,analysis_id,details=True,lock=lock)
    if analysis.status!=AnalysisStatus.COMPLETED:
        raise AnalysisConflict("Analysis must be completed first.")
    stmt=select(ResumeProfile).options(undefer(ResumeProfile.profile_data)).where(
        ResumeProfile.analysis_id==analysis_id)
    if lock:stmt=stmt.with_for_update()
    profile=db.scalar(stmt.execution_options(populate_existing=True))
    if profile is None:raise AnalysisNotFound()
    return analysis,profile


def get_profile(db:Session,user_id:UUID,analysis_id:UUID):
    return _profile(db,user_id,analysis_id)[1]


def _check_revision(profile,revision):
    if profile.revision!=revision:
        raise AnalysisConflict("Profile revision is out of date.")


def _validate_edit(original:AnalysisResult, proposed:AnalysisResult, source:str):
    # Structural/evaluation metadata describes the immutable analysis, not user edits.
    if proposed.analysis_metadata!=original.analysis_metadata or proposed.sections!=original.sections or proposed.quality!=original.quality:
        raise AnalysisConflict("Analysis metadata, sections and quality cannot be changed.")
    by_key={s.normalized_name:s for s in original.skills}
    for skill in proposed.skills:
        previous=by_key.get(skill.normalized_name)
        if skill.source in (SkillSource.EXPLICIT,SkillSource.INFERRED):
            if previous is None or skill.model_dump(exclude={"review_status"})!=previous.model_dump(exclude={"review_status"}):
                raise AnalysisConflict("Edited skills must be marked user-provided or user-corrected.")
        else:
            if skill.evidence and (previous is None or skill.evidence!=previous.evidence):
                raise AnalysisConflict("User-edited skills cannot claim new extraction evidence.")
    for entries in (proposed.skills,proposed.education,proposed.experience,proposed.projects,
                    proposed.languages,proposed.certifications):
        for entry in entries:
            for ev in entry.evidence:
                if source[ev.start_offset:ev.end_offset]!=ev.text:
                    raise AnalysisConflict("Profile evidence must match the original text.")


def change_profile(db:Session,user_id:UUID,analysis_id:UUID,revision:int,*,action:str,
                   data:AnalysisResult|None=None):
    try:
        analysis,profile=_profile(db,user_id,analysis_id,lock=True)
        _check_revision(profile,revision)
        original=AnalysisResult.model_validate(analysis.analysis_result)
        timestamp=now()
        if action=="update":
            if data is None:raise AnalysisConflict("Profile data is required.")
            _validate_edit(original,data,analysis.extracted_text)
            profile.profile_data=data.model_dump(mode="json")
            if profile.reviewed_at is not None:profile.review_status=ProfileReviewStatus.MODIFIED
        elif action=="confirm":
            edited=AnalysisResult.model_validate(profile.profile_data)
            if any(s.review_status==SkillReviewStatus.UNREVIEWED for s in edited.skills):
                raise AnalysisConflict("Confirm or reject every skill before reviewing the profile.")
            profile.review_status=ProfileReviewStatus.REVIEWED
            profile.reviewed_at=timestamp
        elif action=="restore":
            profile.profile_data=original.model_dump(mode="json")
            profile.review_status=ProfileReviewStatus.DRAFT
            profile.reviewed_at=None
        else:
            raise ValueError("Unknown profile operation.")
        profile.updated_at=timestamp
        profile.revision+=1
        db.commit()
        return profile
    except Exception:
        db.rollback()
        raise
