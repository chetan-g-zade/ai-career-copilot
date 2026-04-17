"""
Resume router.

Endpoints:
    POST /api/v1/resumes/upload     — upload + parse a resume file
    GET  /api/v1/resumes            — list current user's resumes
    GET  /api/v1/resumes/{id}       — get resume detail with parsed data
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.resume.schemas import ResumeDetailResponse, ResumeListResponse
from app.application.resume.service import ResumeService
from app.infrastructure.config import settings
from app.infrastructure.database import get_db
from app.infrastructure.logging import get_logger
from app.presentation.dependencies import CurrentUser
from app.presentation.exceptions import ValidationError

router = APIRouter(prefix="/api/v1/resumes", tags=["Resumes"])
logger = get_logger(__name__)


@router.post(
    "/upload",
    response_model=ResumeDetailResponse,
    status_code=201,
    summary="Upload and parse a resume",
    description=(
        "Accepts PDF, DOCX, or TXT. "
        f"Max size: {settings.max_upload_size_mb}MB. "
        "The resume is parsed synchronously with AI — response includes full structured data."
    ),
)
async def upload_resume(
    current_user: CurrentUser,
    file: UploadFile = File(..., description="Resume file (PDF, DOCX, or TXT)"),
    db: AsyncSession = Depends(get_db),
) -> ResumeDetailResponse:
    if not file.filename:
        raise ValidationError("Uploaded file must have a filename.")

    file_bytes = await file.read()

    if len(file_bytes) == 0:
        raise ValidationError("Uploaded file is empty.")

    service = ResumeService(db)
    result = await service.upload(
        user_id=current_user.id,
        filename=file.filename,
        content_type=file.content_type or "",
        file_bytes=file_bytes,
    )

    # Trigger background job matching (non-blocking)
    # Only fires if parse succeeded — service raises on failure before this point
    try:
        from app.infrastructure.celery.tasks.matching import run_match_for_user_task
        run_match_for_user_task.delay(str(current_user.id))
        logger.info(
            "match_task_queued",
            user_id=str(current_user.id),
            resume_id=str(result.id),
        )
    except Exception as exc:
        # Never fail the upload if Celery is unavailable
        logger.warning("match_task_queue_failed", error=str(exc))

    return result


@router.get(
    "",
    response_model=ResumeListResponse,
    summary="List current user's resumes",
)
async def list_resumes(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ResumeListResponse:
    service = ResumeService(db)
    return await service.list_for_user(current_user.id)


@router.get(
    "/{resume_id}",
    response_model=ResumeDetailResponse,
    summary="Get a resume with parsed data",
)
async def get_resume(
    resume_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ResumeDetailResponse:
    service = ResumeService(db)
    return await service.get_detail(resume_id, current_user.id)
