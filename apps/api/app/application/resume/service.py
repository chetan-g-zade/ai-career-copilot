"""
ResumeService — resume upload and AI parsing use cases.

Pipeline for upload():
    1. Validate file size + type
    2. Save file to disk (UPLOAD_DIR/{user_id}/{uuid}.{ext})
    3. Create Resume row (status=PENDING)
    4. Extract raw text from PDF/DOCX/TXT
    5. Call AI provider with resume_parser.txt prompt
    6. Validate AI response against ResumeParsedData schema
    7. Update Resume row (status=COMPLETED, parsed_data=...)
    8. Return ResumeDetailResponse

On any failure after step 3, the Resume row is updated to FAILED
with an error message — the file is kept for debugging.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.resume.repository import ResumeRepository
from app.application.resume.schemas import ResumeDetailResponse, ResumeListResponse, ResumeResponse
from app.domain.resume.enums import ParseStatus, ResumeFileType
from app.domain.resume.schemas import ResumeParsedData
from app.infrastructure.ai.factory import AIProviderFactory
from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger
from app.presentation.exceptions import (
    ExternalServiceError,
    NotFoundError,
    ValidationError as AppValidationError,
)

logger = get_logger(__name__)

# Prompt loaded once at import time.
# parents[5] = monorepo root (ai-career-copilot/)
_PROMPT_PATH = Path(__file__).parents[5] / "prompts" / "resume_parser.txt"


def _load_prompt() -> str:
    try:
        return _PROMPT_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        logger.warning("resume_parser_prompt_not_found", path=str(_PROMPT_PATH))
        return (
            "Extract structured information from this resume. "
            "Return only valid JSON with fields: personal_info, skills, experience, education."
        )


_RESUME_PARSER_PROMPT = _load_prompt()

_ALLOWED_CONTENT_TYPES = {
    "application/pdf": ResumeFileType.PDF,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ResumeFileType.DOCX,
    "text/plain": ResumeFileType.TXT,
}
_ALLOWED_EXTENSIONS = {".pdf": ResumeFileType.PDF, ".docx": ResumeFileType.DOCX, ".txt": ResumeFileType.TXT}


class ResumeService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = ResumeRepository(db)

    async def upload(
        self,
        user_id: uuid.UUID,
        filename: str,
        content_type: str,
        file_bytes: bytes,
    ) -> ResumeDetailResponse:
        # ── 1. Validate ───────────────────────────────────────────
        file_type = self._resolve_file_type(filename, content_type)
        if len(file_bytes) > settings.max_upload_size_bytes:
            raise AppValidationError(
                f"File exceeds maximum size of {settings.max_upload_size_mb}MB."
            )

        # ── 2. Persist file ───────────────────────────────────────
        stored_filename, stored_path = self._save_file(user_id, filename, file_bytes, file_type)

        # ── 3. Deactivate old resumes + create DB row ─────────────
        await self._repo.deactivate_all_for_user(user_id)
        current_count = await self._repo.count_by_user(user_id)
        resume = await self._repo.create(
            user_id=user_id,
            original_filename=filename,
            stored_filename=stored_filename,
            file_type=file_type,
            file_size_bytes=len(file_bytes),
            version=current_count + 1,
        )

        # ── 4. Extract text ───────────────────────────────────────
        await self._repo.update_parse_result(resume.id, status=ParseStatus.PARSING)
        try:
            raw_text = self._extract_text(stored_path, file_type, file_bytes)
        except Exception as exc:
            await self._repo.update_parse_result(
                resume.id,
                status=ParseStatus.FAILED,
                parse_error=f"Text extraction failed: {exc}",
            )
            logger.error("resume_text_extraction_failed", resume_id=str(resume.id), error=str(exc))
            raise AppValidationError(
                "Could not extract text from the uploaded file. "
                "Please ensure the file is not corrupted or password-protected."
            ) from exc

        # ── 5–7. AI parse ─────────────────────────────────────────
        try:
            parsed_data = await self._parse_with_ai(raw_text)
        except (ExternalServiceError, AppValidationError) as exc:
            await self._repo.update_parse_result(
                resume.id,
                status=ParseStatus.FAILED,
                raw_text=raw_text,
                parse_error=str(exc),
            )
            raise

        await self._repo.update_parse_result(
            resume.id,
            status=ParseStatus.COMPLETED,
            raw_text=raw_text,
            parsed_data=parsed_data.model_dump(),
        )

        # ── 8. Return full response ───────────────────────────────
        final = await self._repo.get_by_id(resume.id)
        logger.info(
            "resume_uploaded_and_parsed",
            resume_id=str(resume.id),
            user_id=str(user_id),
            file_type=file_type.value,
        )
        return ResumeDetailResponse.from_orm_with_parsed(final)

    async def get_detail(
        self,
        resume_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ResumeDetailResponse:
        resume = await self._repo.get_by_id_and_user(resume_id, user_id)
        if not resume:
            raise NotFoundError(f"Resume {resume_id} not found.")
        return ResumeDetailResponse.from_orm_with_parsed(resume)

    async def list_for_user(self, user_id: uuid.UUID) -> ResumeListResponse:
        resumes = await self._repo.list_by_user(user_id)
        return ResumeListResponse(
            items=[ResumeResponse.model_validate(r) for r in resumes],
            total=len(resumes),
        )

    # ── Internal helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _resolve_file_type(filename: str, content_type: str) -> ResumeFileType:
        """Resolve file type from extension first, content-type as fallback."""
        ext = Path(filename).suffix.lower()
        if ext in _ALLOWED_EXTENSIONS:
            return _ALLOWED_EXTENSIONS[ext]
        if content_type in _ALLOWED_CONTENT_TYPES:
            return _ALLOWED_CONTENT_TYPES[content_type]
        raise AppValidationError(
            "Unsupported file type. Please upload a PDF, DOCX, or TXT file."
        )

    @staticmethod
    def _save_file(
        user_id: uuid.UUID,
        original_filename: str,
        file_bytes: bytes,
        file_type: ResumeFileType,
    ) -> tuple[str, Path]:
        """Save uploaded bytes to disk, return (stored_filename, full_path)."""
        user_dir = Path(settings.upload_dir) / str(user_id)
        user_dir.mkdir(parents=True, exist_ok=True)

        unique_name = f"{uuid.uuid4()}.{file_type.value}"
        full_path = user_dir / unique_name

        full_path.write_bytes(file_bytes)
        stored_filename = f"{user_id}/{unique_name}"
        return stored_filename, full_path

    @staticmethod
    def _extract_text(path: Path, file_type: ResumeFileType, raw_bytes: bytes) -> str:
        """Extract plain text from the uploaded file."""
        if file_type == ResumeFileType.TXT:
            return raw_bytes.decode("utf-8", errors="replace")

        if file_type == ResumeFileType.PDF:
            import io
            import PyPDF2
            reader = PyPDF2.PdfReader(io.BytesIO(raw_bytes))
            pages = [page.extract_text() or "" for page in reader.pages]
            return "\n".join(pages).strip()

        if file_type == ResumeFileType.DOCX:
            import io
            import docx
            doc = docx.Document(io.BytesIO(raw_bytes))
            return "\n".join(p.text for p in doc.paragraphs if p.text.strip())

        raise AppValidationError(f"Cannot extract text from {file_type}")

    async def _parse_with_ai(self, raw_text: str) -> ResumeParsedData:
        """
        Send raw resume text to the AI provider and parse the response.

        Returns a validated ResumeParsedData object.
        Raises ExternalServiceError or AppValidationError on failure.
        """
        if not raw_text.strip():
            raise AppValidationError("Resume appears to be empty. No text could be extracted.")

        provider = AIProviderFactory.get()
        truncated = raw_text[:12000]  # ~3000 tokens; keep within context limits

        logger.info(
            "resume_parse_ai_request",
            provider=provider.provider_name,
            text_length=len(truncated),
        )

        raw_response = await provider.complete(
            system_prompt=_RESUME_PARSER_PROMPT,
            user_message=f"Parse this resume:\n\n{truncated}",
            temperature=0.1,
            max_tokens=4096,
        )

        # Strip potential markdown code fences from AI response
        cleaned = raw_response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1]
            if cleaned.endswith("```"):
                cleaned = cleaned.rsplit("```", 1)[0]

        try:
            data_dict = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error("resume_parse_invalid_json", raw=cleaned[:200])
            raise ExternalServiceError(
                "AI returned invalid JSON during resume parsing."
            ) from exc

        try:
            return ResumeParsedData.model_validate(data_dict)
        except ValidationError as exc:
            logger.error("resume_parse_schema_mismatch", errors=exc.errors())
            raise ExternalServiceError(
                "AI response did not match expected resume schema."
            ) from exc
