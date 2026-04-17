"""
Job domain value objects.

NormalisedJob is the canonical contract between any job provider and the
application layer. Every provider — mock, LinkedIn, Indeed, etc. — must
return a list of NormalisedJob objects. The service persists these to the
jobs table via upsert.

SalaryRange is stored as JSONB inside the jobs table.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.domain.job.enums import EmploymentType, ExperienceLevel, JobSource


class SalaryRange(BaseModel):
    """Optional salary information."""
    min_amount: int | None = None
    max_amount: int | None = None
    currency: str = "USD"
    period: str = "year"   # year | month | hour

    @property
    def midpoint(self) -> int | None:
        if self.min_amount and self.max_amount:
            return (self.min_amount + self.max_amount) // 2
        return self.min_amount or self.max_amount


class NormalisedJob(BaseModel):
    """
    Provider-agnostic job representation.

    All provider implementations must map their raw data to this schema.
    The application service converts NormalisedJob → Job ORM model.
    """
    # Identity
    external_id: str = Field(description="Provider-assigned unique ID")
    source: JobSource

    # Core fields
    title: str
    company: str
    location: str
    is_remote: bool = False
    description: str
    requirements: str = ""

    # Classification
    employment_type: EmploymentType = EmploymentType.FULL_TIME
    experience_level: ExperienceLevel = ExperienceLevel.MID
    skills_required: list[str] = Field(default_factory=list)
    skills_preferred: list[str] = Field(default_factory=list)

    # Compensation
    salary: SalaryRange | None = None

    # Meta
    apply_url: str = ""
    posted_at: datetime | None = None
    expires_at: datetime | None = None

    # Provider-specific extras (stored as JSONB)
    raw_data: dict[str, Any] = Field(default_factory=dict)
