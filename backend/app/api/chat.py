from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from app.agents.router import rules, local_plan
from app.api.dependencies import get_current_user
from app.api.jobs import JobSummary, list_jobs
from app.api.learning import LearningPlan, plan as learning_plan
from app.api.matching import MatchResults, matches as rank_matches
from app.core.config import settings
from app.core.database import get_db
from app.models import User

router=APIRouter(prefix="/api/v1/chat",tags=["Career assistant"])

class ChatRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    message: str=Field(min_length=1,max_length=1000)
    language: Literal["en","he"]="en"
    analysis_id: UUID | None=None
    job_id: UUID | None=None
    max_age_days: int | None=Field(default=None,ge=1,le=365)

class ChatReply(BaseModel):
    answer: str
    method: Literal["rules","local_llm","rules_fallback"]
    jobs: list[JobSummary]=Field(default_factory=list)
    matches: MatchResults | None=None
    learning: LearningPlan | None=None

@router.post("",response_model=ChatReply)
def chat(body:ChatRequest,response:Response,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    parsed=rules(body.message)
    method="rules"
    if settings.LOCAL_CHAT_MODEL_ENABLED:
        try:
            parsed=local_plan(body.message)
            method="local_llm"
        except (OSError, ValueError, KeyError, TypeError):
            method="rules_fallback"
    he=body.language=="he"
    if parsed.intent=="learning" and body.analysis_id and body.job_id:
        learning=learning_plan(body.analysis_id,body.job_id,response,user,db)
        return ChatReply(answer="הנה מקורות לימוד לפערי המיומנויות." if he else
                         "Here are learning resources for the identified skill gaps.",
                         method=method,learning=learning)
    if parsed.intent=="matches" and body.analysis_id:
        results=rank_matches(body.analysis_id,response,user,db,region=parsed.region,
                             location="",workplace=parsed.workplace,max_age_days=body.max_age_days,
                             method="skills",limit=10)
        return ChatReply(answer="הנה המשרות המדורגות לפי מיומנויות שאישרת." if he else
                         "Here are jobs ranked against your confirmed skills.",
                         method=method,matches=results)
    if parsed.intent in {"jobs","matches"}:
        jobs=list_jobs(db=db,query="",location="",workplace=parsed.workplace,region=parsed.region,
                       max_age_days=body.max_age_days,limit=10,offset=0)
        msg=("הנה המשרות שמצאתי בקטלוג. כדי להתאים לפרופיל, בחר ניתוח קורות חיים מאושר." if he else
             "Here are jobs in the catalog. Select a reviewed resume profile for personalized ranking.")
        return ChatReply(answer=msg,method=method,jobs=[JobSummary.model_validate(j) for j in jobs])
    return ChatReply(answer=("אפשר לחפש משרות, להתאים אותן לפרופיל מאושר או לקבל המלצות לקורסים לאחר בחירת משרה."
                             if he else "I can search jobs, rank them against a reviewed resume, and recommend courses for a selected job."),
                     method=method)
