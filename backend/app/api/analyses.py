"""Authenticated asynchronous resume-analysis endpoints."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas.analysis import AnalysisResponse, AnalysisDetail, AnalysisListResponse
from app.services.analysis_service import (
    request_analysis, list_analyses, owned_analysis, AnalysisNotFound, AnalysisConflict,
)

router=APIRouter(prefix="/api/v1",tags=["Resume analyses"])


@router.post("/resumes/{resume_id}/analyses",response_model=AnalysisResponse,status_code=202)
def create_analysis(resume_id:UUID,response:Response,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    try:
        result=request_analysis(db,user.id,resume_id)
    except AnalysisNotFound as exc:
        raise HTTPException(404,"Resume not found") from exc
    except AnalysisConflict as exc:
        raise HTTPException(409,str(exc)) from exc
    response.headers["Location"]=f"/api/v1/analyses/{result.id}"
    response.headers["Cache-Control"]="no-store"
    return result


@router.get("/resumes/{resume_id}/analyses",response_model=AnalysisListResponse)
def history(resume_id:UUID,response:Response,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    try:
        results=list_analyses(db,user.id,resume_id)
    except AnalysisNotFound as exc:
        raise HTTPException(404,"Resume not found") from exc
    response.headers["Cache-Control"]="no-store"
    return AnalysisListResponse(items=[AnalysisResponse.model_validate(row) for row in results],total=len(results))


@router.get("/analyses/{analysis_id}",response_model=AnalysisDetail)
def details(analysis_id:UUID,response:Response,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    try:
        result=owned_analysis(db,user.id,analysis_id,details=True)
    except AnalysisNotFound as exc:
        raise HTTPException(404,"Analysis not found") from exc
    response.headers["Cache-Control"]="no-store"
    return result
