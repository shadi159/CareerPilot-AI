"""Private automation interface; disabled unless a distinct secret is configured."""
import secrets
from typing import Annotated
from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel
from app.automation.job_refresh import run_refresh, RefreshBusy
from app.core.config import settings

router=APIRouter(prefix="/api/v1/internal",tags=["Operator automation"])

class BoardResult(BaseModel):
    provider: str
    board: str
    status: str
    count: int | None

@router.post("/jobs/refresh",response_model=list[BoardResult])
def refresh_jobs(response:Response,token:Annotated[str|None,Header(alias="X-Automation-Token")]=None):
    response.headers["Cache-Control"]="no-store"
    secret=settings.AUTOMATION_TOKEN
    if secret is None:
        raise HTTPException(404,"Not found")
    if token is None or len(token)>256 or not secrets.compare_digest(token.encode(),secret.get_secret_value().encode()):
        raise HTTPException(403,"Forbidden")
    try:
        results=run_refresh(settings.JOB_BOARDS_CONFIG)
    except RefreshBusy as exc:
        raise HTTPException(409,"Refresh already running") from exc
    except (ValueError,OSError) as exc:
        raise HTTPException(503,"Job board configuration unavailable") from exc
    if any(r["status"]=="failed" for r in results):
        response.status_code=502
    return results
