"""Resume domain enumerations."""

from __future__ import annotations

import enum


class ParseStatus(str, enum.Enum):
    """
    Lifecycle of a resume parse operation.

        PENDING   — file uploaded, parse not yet started
        PARSING   — AI extraction in progress
        COMPLETED — parsed_data populated successfully
        FAILED    — parsing failed; error_message populated
    """
    PENDING = "pending"
    PARSING = "parsing"
    COMPLETED = "completed"
    FAILED = "failed"


class ResumeFileType(str, enum.Enum):
    """Supported upload formats."""
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
