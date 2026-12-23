"""Public API response contracts for a user's resume analysis."""
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict
from app.core.enums import AnalysisStatus, DetectedLanguage
from .analysis_result import AnalysisResult


class AnalysisResponse(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id: UUID
    resume_id: UUID
    status: AnalysisStatus
    detected_language: DetectedLanguage|None
    schema_version: str
    pipeline_version: str
    model_name: str|None
    model_revision: str|None
    processing_time_ms: int|None
    error_code: str|None
    error_message: str|None
    created_at: datetime
    updated_at: datetime
    started_at: datetime|None
    completed_at: datetime|None


class AnalysisDetail(AnalysisResponse):
    extracted_text: str|None
    analysis_result: AnalysisResult|None


class AnalysisListResponse(BaseModel):
    items: list[AnalysisResponse]
    total: int
