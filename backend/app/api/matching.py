from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import select, or_, and_
from sqlalchemy.orm import Session
from app.api.dependencies import get_current_user
from app.api.jobs import JobSummary, NORTH_LOCATIONS, JUNIOR_TITLES
from app.core.database import get_db
from app.jobs.matching import compare_skills, combined_score, semantic_scores
from app.jobs.requirements import RequirementSignals, requirement_signals
from app.ml.semantic_extractor import ModelLoadingError
from app.models import User, Job
from app.schemas.analysis_result import AnalysisResult
from app.services.analysis_service import AnalysisConflict, AnalysisNotFound
from app.services.profile_service import get_profile

router = APIRouter(prefix="/api/v1/analyses", tags=["Job matching"])

class Match(BaseModel):
    job: JobSummary
    score: float | None
    mentioned_skill_coverage: float | None
    semantic_similarity: float | None
    matched_skills: list[str]
    unconfirmed_or_missing_skills: list[str]
    requirement_signals: RequirementSignals

class MatchResults(BaseModel):
    profile_revision: int
    method: str
    candidates_evaluated: int
    truncated: bool
    items: list[Match]
    interpretation: str = "Heuristic similarity to listed skills, not qualification or hiring probability."

def reviewed_profile(db, user_id, analysis_id):
    try:
        profile = get_profile(db, user_id, analysis_id)
    except AnalysisNotFound as exc:
        raise HTTPException(404, "Profile not found") from exc
    except AnalysisConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    if profile.review_status != "reviewed":
        raise HTTPException(409, "Confirm the current profile before matching jobs")
    return profile, AnalysisResult.model_validate(profile.profile_data)

@router.get("/{analysis_id}/matches", response_model=MatchResults)
def matches(analysis_id: UUID, response: Response, user: User = Depends(get_current_user),
            db: Session = Depends(get_db),
            region: Literal["north_israel"] | None = None,
            location: Annotated[str, Query(max_length=100)] = "",
            query: Annotated[str, Query(max_length=100)] = "",
            junior: bool = False,
            workplace: Literal["remote", "hybrid", "onsite", "unknown"] | None = None,
            max_age_days: Annotated[int | None, Query(ge=1, le=365)] = None,
            method: Literal["skills", "hybrid"] = "skills",
            limit: Annotated[int, Query(ge=1, le=50)] = 20):
    response.headers["Cache-Control"] = "no-store"
    record, profile = reviewed_profile(db, user.id, analysis_id)
    stmt = select(Job).where(Job.active.is_(True))
    if region:
        stmt = stmt.where(or_(*(Job.location.icontains(city, autoescape=True) for city in NORTH_LOCATIONS)))
    if query:
        stmt=stmt.where(or_(Job.title.icontains(query,autoescape=True),Job.description.icontains(query,autoescape=True),Job.company.icontains(query,autoescape=True)))
    if junior:
        stmt=stmt.where(or_(*(Job.title.icontains(term,autoescape=True) for term in JUNIOR_TITLES)))
    if location:
        stmt = stmt.where(Job.location.icontains(location, autoescape=True))
    if workplace:
        stmt = stmt.where(Job.workplace == workplace)
    if max_age_days is not None:
        now = datetime.now(timezone.utc)
        stmt = stmt.where(
        or_(
            Job.published_at.is_(None),
            and_(
                Job.published_at >= now - timedelta(days=max_age_days),
                Job.published_at <= now
            )
        )
    )
    candidates = db.scalars(stmt.order_by(Job.published_at.desc().nulls_last(),Job.id).limit(101)).all()
    truncated = len(candidates) > 100
    jobs = candidates[:100]
    try:
        semantics = semantic_scores(profile, [f"{job.title} {job.description[:1000]}" for job in jobs]) if method == "hybrid" else [None]*len(jobs)
    except (ModelLoadingError, ValueError, RuntimeError) as exc:
        raise HTTPException(503, "Local semantic matching unavailable; use skills mode or provision model") from exc
    items = []
    for job, semantic in zip(jobs, semantics):
        comparison = compare_skills(profile,job.title,job.description)
        items.append(Match(job=JobSummary.model_validate(job),
            score=combined_score(comparison.coverage,semantic),
            mentioned_skill_coverage=comparison.coverage,semantic_similarity=semantic,
            matched_skills=list(comparison.matched),unconfirmed_or_missing_skills=list(comparison.missing),
            requirement_signals=requirement_signals(job.description)))
    items.sort(key=lambda item: (item.score is not None, item.score or 0), reverse=True)
    return MatchResults(profile_revision=record.revision,method=method,candidates_evaluated=len(jobs),
                        truncated=truncated,items=items[:limit])
