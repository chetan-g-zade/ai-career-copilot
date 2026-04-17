"""Job application-layer request/response DTOs."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.domain.job.enums import EmploymentType, ExperienceLevel, JobSource, JobStatus
from app.domain.job.schemas import SalaryRange


class JobResponse(BaseModel):
    """Safe serialisation of a Job ORM row."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source: JobSource
    external_id: str
    title: str
    company: str
    location: str
    is_remote: bool
    description: str
    requirements: str
    employment_type: EmploymentType
    experience_level: ExperienceLevel
    skills_required: list[str]
    skills_preferred: list[str]
    salary: SalaryRange | None
    apply_url: str
    status: JobStatus
    posted_at: datetime | None
    created_at: datetime

    @classmethod
    def from_orm(cls, job: object) -> "JobResponse":
        from app.domain.job.models import Job as JobModel
        j: JobModel = job  # type: ignore[assignment]
        return cls(
            id=j.id,
            source=j.source,
            external_id=j.external_id,
            title=j.title,
            company=j.company,
            location=j.location,
            is_remote=j.is_remote,
            description=j.description,
            requirements=j.requirements,
            employment_type=j.employment_type,
            experience_level=j.experience_level,
            skills_required=j.skills_required or [],
            skills_preferred=j.skills_preferred or [],
            salary=SalaryRange.model_validate(j.salary) if j.salary else None,
            apply_url=j.apply_url,
            status=j.status,
            posted_at=j.posted_at,
            created_at=j.created_at,
        )


class JobListResponse(BaseModel):
    items: list[JobResponse]
    total: int
    page: int
    page_size: int
    pages: int


class SyncResponse(BaseModel):
    created: int
    updated: int
    total_fetched: int
    provider: str
    duration_ms: float
