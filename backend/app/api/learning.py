from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.dependencies import get_current_user
from app.api.matching import reviewed_profile
from app.core.database import get_db
from app.jobs.learning import CATALOG, CATALOG_VERSION, recommend
from app.jobs.matching import compare_skills
from app.models import Job, User
from app.jobs.location import geographic_filter

router=APIRouter(prefix="/api/v1/analyses",tags=["Skill gaps and learning"])

class CourseRecommendation(BaseModel):
    title: str
    provider: str
    url: str
    format: str
    covers: list[str]

class LearningPlan(BaseModel):
    profile_revision: int
    job_id: UUID
    catalog_version: str
    unconfirmed_or_missing_skills: list[str]
    resources: list[CourseRecommendation]
    uncovered_skills: list[str]
    note: str = "Free-to-read materials; optional certificates, compute, or accounts may have separate conditions. A skill mention is not necessarily a requirement."

@router.get("/{analysis_id}/jobs/{job_id}/learning",response_model=LearningPlan)
def plan(analysis_id: UUID,job_id: UUID,response: Response,user:User=Depends(get_current_user),
         db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    record,profile=reviewed_profile(db,user.id,analysis_id)
    job = db.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.active.is_(True),
            geographic_filter(),
        )
    )
    if job is None:
        raise HTTPException(404,"Job not found")
    gaps=compare_skills(profile,job.title,job.description)
    recommendations,uncovered=recommend(gaps)
    return LearningPlan(profile_revision=record.revision,job_id=job.id,catalog_version=CATALOG_VERSION,
        unconfirmed_or_missing_skills=list(gaps.missing),uncovered_skills=uncovered,
        resources=[CourseRecommendation(title=r.title,provider=r.provider,url=r.url,format=r.format,
                                          covers=list(covered)) for r,covered in recommendations])

@router.get("/learning/catalog",response_model=list[CourseRecommendation])
def learning_catalog(user:User=Depends(get_current_user)):
    """Curated public resources, available independently of a selected job."""
    return [CourseRecommendation(title=r.title,provider=r.provider,url=r.url,format=r.format,
                                 covers=list(r.skills)) for r in CATALOG]
