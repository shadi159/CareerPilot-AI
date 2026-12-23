"""Validated contract for an immutable analysis and a user-edited profile."""
from typing import Annotated, Literal, Self
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.constants import MAX_ANALYSIS_RESULT_SIZE, MAX_SKILLS_PER_PROFILE
from app.core.enums import ExtractionMethod, SkillReviewStatus, SkillSource

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
DateText = Annotated[str, StringConstraints(pattern=r"^\d{4}(?:-\d{2}(?:-\d{2})?)?$")]
Proficiency = Literal["native","fluent","advanced","intermediate","basic","beginner","expert"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(Contract):
    text: str = Field(min_length=1, max_length=2000)
    section: str | None = None
    page: int | None = Field(default=None, ge=1, le=50)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=1)

    @model_validator(mode="after")
    def valid_span(self) -> Self:
        if self.end_offset - self.start_offset != len(self.text):
            raise ValueError("Evidence span must match original text length.")
        return self


class Links(Contract):
    linkedin: ShortText | None = None
    github: ShortText | None = None
    portfolio: ShortText | None = None


class PersonalInfo(Contract):
    full_name: ShortText | None = None
    email: ShortText | None = None
    phone: ShortText | None = None
    location: ShortText | None = None
    links: Links = Field(default_factory=Links)


class ProfessionalSummary(Contract):
    text: str | None = Field(default=None, max_length=10000)
    job_titles: list[ShortText] = Field(default_factory=list,max_length=50)


class Skill(Contract):
    name: ShortText
    normalized_name: ShortText
    category: ShortText
    proficiency: Proficiency | None = None
    source: SkillSource
    extraction_method: ExtractionMethod | None = None
    confidence: float | None = Field(default=None,ge=0,le=1)
    review_status: SkillReviewStatus = SkillReviewStatus.UNREVIEWED
    evidence: list[Evidence] = Field(default_factory=list,max_length=20)

    @model_validator(mode="after")
    def source_consistency(self) -> Self:
        if self.source in (SkillSource.EXPLICIT, SkillSource.INFERRED):
            if self.extraction_method is None or not self.evidence:
                raise ValueError("AI-extracted skills require a method and evidence.")
        elif self.extraction_method is not None or self.confidence is not None:
            raise ValueError("User-provided or corrected skills cannot claim model confidence.")
        return self


class Grade(Contract):
    value: float
    scale: float | None = Field(default=None,gt=0)


class DatedRecord(Contract):
    start_date: DateText | None = None
    end_date: DateText | None = None
    evidence: list[Evidence] = Field(default_factory=list,max_length=20)


class Education(DatedRecord):
    institution: ShortText | None = None
    degree: ShortText | None = None
    field_of_study: ShortText | None = None
    is_ongoing: bool | None = None
    grade: Grade | None = None


class Experience(DatedRecord):
    company: ShortText | None = None
    job_title: ShortText | None = None
    employment_type: ShortText | None = None
    location: ShortText | None = None
    is_current: bool | None = None
    description: list[str] = Field(default_factory=list,max_length=100)
    skills: list[ShortText] = Field(default_factory=list,max_length=MAX_SKILLS_PER_PROFILE)


class Project(DatedRecord):
    name: ShortText
    description: str | None = Field(default=None,max_length=10000)
    role: ShortText | None = None
    technologies: list[ShortText] = Field(default_factory=list,max_length=MAX_SKILLS_PER_PROFILE)
    url: ShortText | None = None


class Language(Contract):
    name: ShortText
    language_code: str | None = Field(default=None,max_length=10)
    proficiency: Proficiency | None = None
    evidence: list[Evidence] = Field(default_factory=list,max_length=20)


class Certification(Contract):
    name: ShortText
    issuer: ShortText | None = None
    issue_date: DateText | None = None
    expiration_date: DateText | None = None
    credential_url: ShortText | None = None
    is_ongoing: bool | None = None
    evidence: list[Evidence] = Field(default_factory=list,max_length=20)


class SectionResult(Contract):
    type: ShortText
    original_heading: ShortText | None = None
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=1)

    @model_validator(mode="after")
    def positive_span(self) -> Self:
        if self.end_offset <= self.start_offset:
            raise ValueError("Section has invalid offsets.")
        return self


class Statistics(Contract):
    character_count: int = Field(default=0,ge=0)
    word_count: int = Field(default=0,ge=0)
    sections_detected: int = Field(default=0,ge=0)
    explicit_skills_count: int = Field(default=0,ge=0)
    inferred_skills_count: int = Field(default=0,ge=0)


class Quality(Contract):
    warnings: list[ShortText] = Field(default_factory=list,max_length=100)
    missing_sections: list[ShortText] = Field(default_factory=list,max_length=50)
    statistics: Statistics = Field(default_factory=Statistics)


class AnalysisMetadata(Contract):
    extraction_method: ExtractionMethod = ExtractionMethod.RULE_BASED
    taxonomy_version: str = "1.0.0"
    model_id: str | None = None
    model_revision: str | None = None


class AnalysisResult(Contract):
    personal_info: PersonalInfo = Field(default_factory=PersonalInfo)
    professional_summary: ProfessionalSummary = Field(default_factory=ProfessionalSummary)
    skills: list[Skill] = Field(default_factory=list,max_length=MAX_SKILLS_PER_PROFILE)
    education: list[Education] = Field(default_factory=list,max_length=100)
    experience: list[Experience] = Field(default_factory=list,max_length=100)
    projects: list[Project] = Field(default_factory=list,max_length=100)
    languages: list[Language] = Field(default_factory=list,max_length=100)
    certifications: list[Certification] = Field(default_factory=list,max_length=100)
    sections: list[SectionResult] = Field(default_factory=list,max_length=500)
    quality: Quality = Field(default_factory=Quality)
    analysis_metadata: AnalysisMetadata = Field(default_factory=AnalysisMetadata)

    @model_validator(mode="after")
    def validate_result(self) -> Self:
        if len({s.normalized_name for s in self.skills}) != len(self.skills):
            raise ValueError("Duplicate normalized skill.")
        if len(self.model_dump_json().encode("utf-8")) > MAX_ANALYSIS_RESULT_SIZE:
            raise ValueError("Analysis result exceeds maximum size.")
        return self
