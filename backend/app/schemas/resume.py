
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ResumeBase(BaseModel):
    original_filename: str = Field(
        min_length=1,
        max_length=255,
    )

    file_extension: Literal["pdf", "docx"]

    mime_type: Literal[
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ]

    file_size: int = Field(
        gt=0,
        le=10 * 1024 * 1024,
    )


class ResumeResponse(ResumeBase):
    id: UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResumeListResponse(BaseModel):
    items: list[ResumeResponse]
    total: int = Field(ge=0)
