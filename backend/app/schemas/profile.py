from datetime import datetime
from uuid import UUID
from pydantic import BaseModel,ConfigDict,Field
from app.core.enums import ProfileReviewStatus
from .analysis_result import AnalysisResult


class ProfileResponse(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:UUID
    analysis_id:UUID
    profile_data:AnalysisResult
    schema_version:str
    review_status:ProfileReviewStatus
    revision:int
    created_at:datetime
    updated_at:datetime
    reviewed_at:datetime|None


class ProfileRevision(BaseModel):
    model_config=ConfigDict(extra="forbid")
    revision:int=Field(ge=1)


class ProfileUpdate(ProfileRevision):
    profile_data:AnalysisResult
