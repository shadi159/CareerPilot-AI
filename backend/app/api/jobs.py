from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, or_, and_
from sqlalchemy.orm import Session
from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.job import Job
from app.jobs.lead_sources import SOURCES, Source

# Conservative explicit locality aliases; an unknown location never matches.
NORTH_LOCATIONS = (
    "Haifa", "Yokneam", "Yoqneam", "Nazareth", "Galilee", "Golan", "Kiryat Shmona",
    "Qiryat Shemona", "Tel Hai", "Karmiel", "Acre", "Akko", "Nahariya", "Tiberias",
    "Afula", "Migdal Haemek", "North District", "Northern District",
    "חיפה", "יקנעם", "יוקנעם", "נצרת", "גליל", "גולן", "קריית שמונה", "קרית שמונה",
    "תל חי", "כרמיאל", "עכו", "נהריה", "טבריה", "עפולה", "מגדל העמק", "מחוז הצפון",
)

JUNIOR_TITLES = ("junior", "entry level", "entry-level", "graduate", "early career", "new grad", "ג׳וניור", "ג'וניור", "בוגר")

router = APIRouter(prefix="/api/v1/jobs", tags=["Job discovery"],
                   dependencies=[Depends(get_current_user)])

class JobSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    company: str
    discovery_source: str | None = None
    title: str
    location: str
    workplace: str
    url: str
    published_at: datetime | None
    seen_at: datetime

class JobDetail(JobSummary):
    description: str

@router.get("", response_model=list[JobSummary])
def list_jobs(db: Session = Depends(get_db),
              query: Annotated[str, Query(max_length=100)] = "",
              location: Annotated[str, Query(max_length=100)] = "",
              workplace: Literal["remote", "hybrid", "onsite", "unknown"] | None = None,
              region: Literal["north_israel"] | None = None,
              junior: bool = False,
              max_age_days: Annotated[int | None, Query(ge=1, le=365)] = None,
              limit: Annotated[int, Query(ge=1, le=100)] = 50,
              offset: Annotated[int, Query(ge=0, le=10000)] = 0):
    stmt = select(Job).where(Job.active.is_(True))
    if query:
        stmt = stmt.where(or_(Job.title.icontains(query, autoescape=True),
                              Job.company.icontains(query, autoescape=True),
                              Job.description.icontains(query, autoescape=True)))
    if junior:
        stmt = stmt.where(or_(*(Job.title.icontains(term, autoescape=True) for term in JUNIOR_TITLES)))
    if location:
        stmt = stmt.where(Job.location.icontains(location, autoescape=True))
    if region == "north_israel":
        stmt = stmt.where(or_(*(Job.location.icontains(city, autoescape=True) for city in NORTH_LOCATIONS)))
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
    return db.scalars(stmt.order_by(Job.published_at.desc().nulls_last(), Job.id)
                      .limit(limit).offset(offset)).all()

@router.get("/sources", response_model=list[Source])
def discovery_sources():
    return SOURCES

@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: UUID, db: Session = Depends(get_db)):
    job = db.scalar(select(Job).where(Job.id == job_id, Job.active.is_(True)))
    if job is None:
        raise HTTPException(404, "Job not found")
    return job
