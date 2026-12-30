from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from app.agents.router import rules, local_plan, should_use_local_model
from app.agents.geography import detect_geography
from app.agents.language import resolve_chat_language
from app.api.dependencies import get_current_user
from app.api.jobs import JobSummary, list_jobs
from app.api.learning import LearningPlan, CourseRecommendation, plan as learning_plan
from app.jobs.learning import recommend
from app.jobs.matching import SkillMatch
from app.ml.rule_based_extractor import extract_skills
from app.services.extraction import ExtractionResult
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
    courses: list[CourseRecommendation]=Field(default_factory=list)

@router.post("",response_model=ChatReply)
def chat(body:ChatRequest,response:Response,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    parsed=rules(body.message)
    method="rules"
    response_language = resolve_chat_language(body.message, body.language)
    he = response_language == "he"

    geography = detect_geography(body.message)

    if geography.unsupported:
        return ChatReply(
            answer=(
                "CareerPilot AI מיועד לחיפוש משרות בישראל בלבד. "
                "המיקום שביקשת אינו נתמך כרגע. "
                "ניתן לחפש משרות בישראל, בצפון או בערים נתמכות בישראל."
                if he else
                "CareerPilot AI focuses exclusively on the Israeli job market. "
                "The requested location is currently not supported. "
                "You can search for jobs in Israel, Northern Israel, "
                "or supported Israeli cities."
            ),
            method=method,
        )

    if (
        settings.LOCAL_CHAT_MODEL_ENABLED
        and should_use_local_model(body.message, parsed)
    ):
        try:
            parsed = local_plan(body.message)
            method = "local_llm"
        except (OSError, ValueError, KeyError, TypeError):
            method = "rules_fallback"

    search_location = geography.location or ""
    search_region = geography.region or parsed.region

    if parsed.intent=="learning" and parsed.query:
        keys=tuple(s.normalized_name for s in extract_skills(ExtractionResult("docx",body.message,0),()))
        resources,_=recommend(SkillMatch((),keys,0))
        courses=[CourseRecommendation(title=r.title,provider=r.provider,url=r.url,format=r.format,covers=list(covered)) for r,covered in resources]
        return ChatReply(answer=("הנה מקורות לימוד מתאימים לנושא שביקשת." if courses else "לא נמצאו מקורות מתאימים בקטלוג המקומי.") if he else ("Here are learning resources for your requested topic." if courses else "No suitable resources in the local catalog."),method=method,courses=courses)
    if parsed.intent=="profile":
        return ChatReply(answer="בחר את קורות החיים בלשונית קורות חיים והפעל ניתוח חדש. לאחר מכן סקור ואשר את הפרופיל." if he else "Select a resume in the Resume & skills tab, run analysis, then review and confirm the resulting profile.",method=method)
    if parsed.intent=="learning" and body.analysis_id and body.job_id:
        learning=learning_plan(body.analysis_id,body.job_id,response,user,db)
        return ChatReply(answer="הנה מקורות לימוד לפערי המיומנויות." if he else
                         "Here are learning resources for the identified skill gaps.",
                         method=method,learning=learning)
    if parsed.intent=="matches" and body.analysis_id:

        results = rank_matches(
            body.analysis_id,
            response,
            user,
            db,
            region=search_region,
            location=search_location,
            query=parsed.query or "",
            junior=parsed.junior,
            workplace=parsed.workplace,
            max_age_days=body.max_age_days,
            method="skills",
            limit=10,
        )

        return ChatReply(answer="הנה המשרות המדורגות לפי מיומנויות שאישרת." if he else
                         "Here are jobs ranked against your confirmed skills.",
                         method=method,matches=results)
    if parsed.intent in {"jobs","matches"}:

        jobs = list_jobs(
            db=db,
            query=parsed.query or "",
            location=search_location,
            workplace=parsed.workplace,
            region=search_region,
            junior=parsed.junior,
            max_age_days=body.max_age_days,
            limit=10,
            offset=0,
        )

        msg=("הנה המשרות שמצאתי בקטלוג. כדי להתאים לפרופיל, בחר ניתוח קורות חיים מאושר." if he else
             "Here are jobs in the catalog. Select a reviewed resume profile for personalized ranking.")
        return ChatReply(answer=msg,method=method,jobs=[JobSummary.model_validate(j) for j in jobs])
    return ChatReply(answer=("אפשר לחפש משרות, להתאים אותן לפרופיל מאושר או לקבל המלצות לקורסים לאחר בחירת משרה."
                             if he else "I can search jobs, rank them against a reviewed resume, and recommend courses for a selected job."),
                     method=method)
