
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered personal career assistant",
    version=settings.APP_VERSION
)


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
