"""
Resume parsed data value objects.

These Pydantic models mirror the JSON schema defined in
prompts/resume_parser.txt exactly. The AI output is validated
against these models before being persisted to the database.

If the AI returns data that doesn't conform, we raise rather than
silently store garbage.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class PersonalInfo(BaseModel):
    full_name: str
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None


class SkillSet(BaseModel):
    technical: list[str] = Field(default_factory=list)
    soft: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    frameworks: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)


class ExperienceEntry(BaseModel):
    company: str
    title: str
    location: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    is_current: bool = False
    description: str = ""
    achievements: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)


class EducationEntry(BaseModel):
    institution: str
    degree: str
    field_of_study: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    gpa: str | None = None
    honors: list[str] = Field(default_factory=list)


class ProjectEntry(BaseModel):
    name: str
    description: str = ""
    url: str | None = None
    technologies: list[str] = Field(default_factory=list)
    highlights: list[str] = Field(default_factory=list)


class ResumeParsedData(BaseModel):
    """
    Fully structured representation of a parsed resume.

    Stored as JSONB in the `resumes.parsed_data` column.
    Mirrors prompts/resume_parser.txt output schema exactly.
    """
    personal_info: PersonalInfo
    summary: str | None = None
    skills: SkillSet = Field(default_factory=SkillSet)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    education: list[EducationEntry] = Field(default_factory=list)
    projects: list[ProjectEntry] = Field(default_factory=list)
    total_years_experience: float | None = None
    seniority_level: str | None = None

    def all_skills(self) -> list[str]:
        """Flat list of every skill mentioned — useful for matching."""
        s = self.skills
        return list({
            *s.technical, *s.soft, *s.languages,
            *s.tools, *s.frameworks, *s.certifications,
        })

    def all_technologies(self) -> list[str]:
        """All technologies from experience + projects."""
        tech: set[str] = set()
        for exp in self.experience:
            tech.update(exp.technologies)
        for proj in self.projects:
            tech.update(proj.technologies)
        return list(tech)
