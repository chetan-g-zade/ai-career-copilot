"""
Tests for resume service logic (no DB, no AI calls).
"""

from __future__ import annotations

import pytest

from app.domain.resume.enums import ResumeFileType
from app.application.resume.service import ResumeService
from app.presentation.exceptions import ValidationError


class TestFileTypeResolution:
    def test_pdf_by_extension(self) -> None:
        ft = ResumeService._resolve_file_type("resume.pdf", "application/octet-stream")
        assert ft == ResumeFileType.PDF

    def test_docx_by_extension(self) -> None:
        ft = ResumeService._resolve_file_type("cv.docx", "")
        assert ft == ResumeFileType.DOCX

    def test_txt_by_extension(self) -> None:
        ft = ResumeService._resolve_file_type("resume.txt", "")
        assert ft == ResumeFileType.TXT

    def test_pdf_by_content_type_fallback(self) -> None:
        ft = ResumeService._resolve_file_type("noext", "application/pdf")
        assert ft == ResumeFileType.PDF

    def test_invalid_extension_raises(self) -> None:
        with pytest.raises(ValidationError, match="Unsupported"):
            ResumeService._resolve_file_type("photo.jpg", "image/jpeg")

    def test_extension_takes_priority_over_content_type(self) -> None:
        ft = ResumeService._resolve_file_type("resume.pdf", "text/plain")
        assert ft == ResumeFileType.PDF


class TestTextExtraction:
    def test_txt_extraction(self) -> None:
        content = b"Jane Doe\nSoftware Engineer\nPython, FastAPI"
        text = ResumeService._extract_text(None, ResumeFileType.TXT, content)  # type: ignore
        assert "Jane Doe" in text
        assert "Python" in text

    def test_txt_utf8_with_special_chars(self) -> None:
        content = "Résumé — José García".encode("utf-8")
        text = ResumeService._extract_text(None, ResumeFileType.TXT, content)  # type: ignore
        assert "José" in text


class TestResumeParsedData:
    def test_all_skills_deduplicates(self) -> None:
        from app.domain.resume.schemas import ResumeParsedData, PersonalInfo, SkillSet
        data = ResumeParsedData(
            personal_info=PersonalInfo(full_name="Test"),
            skills=SkillSet(technical=["Python", "Python", "FastAPI"]),
        )
        skills = data.all_skills()
        assert skills.count("Python") == 1

    def test_all_technologies_merges_experience_and_projects(self) -> None:
        from app.domain.resume.schemas import (
            ResumeParsedData, PersonalInfo, ExperienceEntry, ProjectEntry
        )
        data = ResumeParsedData(
            personal_info=PersonalInfo(full_name="Test"),
            experience=[ExperienceEntry(company="A", title="Dev", technologies=["Go"])],
            projects=[ProjectEntry(name="P", technologies=["Rust"])],
        )
        techs = data.all_technologies()
        assert "Go" in techs
        assert "Rust" in techs

    def test_empty_resume_still_validates(self) -> None:
        from app.domain.resume.schemas import ResumeParsedData, PersonalInfo
        data = ResumeParsedData(personal_info=PersonalInfo(full_name="Anonymous"))
        assert data.total_years_experience is None
        assert data.all_skills() == []
