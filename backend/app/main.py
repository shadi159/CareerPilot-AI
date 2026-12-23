
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.http_security import HttpSecurity
from app.core.database import get_db
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.api.auth import router as auth_router
from app.api.resumes import router as resumes_router
from app.api.analyses import router as analyses_router
from app.api.profiles import router as profiles_router
from app.api.jobs import router as jobs_router
from app.api.matching import router as matching_router
from app.api.learning import router as learning_router
from app.api.chat import router as chat_router
from app.api.automation import router as automation_router
from app.api.google_auth import router as google_router


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered personal career assistant",
    version=settings.APP_VERSION
)

app.add_middleware(HttpSecurity)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
):
    errors = [
        {
            "loc": error["loc"],
            "msg": error["msg"],
            "type": error["type"]
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={"detail": errors}
    )

app.include_router(auth_router)
app.include_router(resumes_router)
app.include_router(analyses_router)
app.include_router(profiles_router)
app.include_router(jobs_router)
app.include_router(matching_router)
app.include_router(learning_router)
app.include_router(chat_router)
app.include_router(automation_router)
app.include_router(google_router)

@app.get("/")
def root():
    return {
        "message": "Welcome to CareerPilot AI",
        "version": settings.APP_VERSION
    }


@app.get("/api/v1/health")
def health_check():
    return {
        "status": "healthy",
        "service": "CareerPilot AI Backend"
    }


@app.get("/api/v1/health/database")
def database_health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected"
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )
