"""Job domain enumerations."""

from __future__ import annotations

import enum


class JobSource(str, enum.Enum):
    """Where the job listing originated."""
    MOCK = "mock"
    LINKEDIN = "linkedin"
    INDEED = "indeed"
    GLASSDOOR = "glassdoor"
    REMOTIVE = "remotive"
    GREENHOUSE = "greenhouse"


class EmploymentType(str, enum.Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    FREELANCE = "freelance"
    INTERNSHIP = "internship"


class ExperienceLevel(str, enum.Enum):
    INTERN = "intern"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    PRINCIPAL = "principal"
    EXECUTIVE = "executive"


class JobStatus(str, enum.Enum):
    """Whether the listing is still open."""
    ACTIVE = "active"
    CLOSED = "closed"
    EXPIRED = "expired"
