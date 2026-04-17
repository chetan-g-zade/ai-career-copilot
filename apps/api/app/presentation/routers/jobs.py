"""
Jobs router.

Endpoints:
    GET  /api/v1/jobs           — paginated + filtered job list
    GET  /api/v1/jobs/{id}      — job detail
    POST /api/v1/jobs/sync      — trigger provider sync (authenticated)
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.job.schemas import JobListResponse, JobResponse, SyncResponse
from app.application.job.service import JobService
from app.infrastructure.jobs.factory import JobProviderFactory
from app.infrastructure.database import get_db
from app.presentation.dependencies import CurrentUser

router = APIRouter(prefix="/api/v1/jobs", tags=["Jobs"])


@router.get(
    "",
    response_model=JobListResponse,
    summary="List active job listings",
)
async def list_jobs(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    q: str | None = Query(default=None, description="Search title, company, or description"),
    location: str | None = Query(default=None, description="Filter by location"),
    employment_type: str | None = Query(default=None, description="full_time | part_time | contract | internship"),
    experience_level: str | None = Query(default=None, description="intern | junior | mid | senior | lead | principal"),
    is_remote: bool | None = Query(default=None, description="Filter remote-only jobs"),
    min_salary: int | None = Query(default=None, description="Minimum salary (USD/year)"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> JobListResponse:
    service = JobService(db)
    return await service.list_jobs(
        search=q,
        location=location,
        employment_type=employment_type,
        experience_level=experience_level,
        is_remote=is_remote,
        min_salary=min_salary,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{job_id}",
    response_model=JobResponse,
    summary="Get job detail",
)
async def get_job(
    job_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    service = JobService(db)
    return await service.get_job(job_id)


@router.post(
    "/sync",
    response_model=SyncResponse,
    summary="Sync jobs from a provider",
    description=(
        "Fetches jobs from the specified provider and upserts them into the database. "
        f"Available providers: {JobProviderFactory.available()}"
    ),
)
async def sync_jobs(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    provider: str = Query(default="mock", description="Provider name"),
    limit: int = Query(default=100, ge=1, le=500, description="Max jobs to fetch"),
) -> SyncResponse:
    service = JobService(db)
    return await service.sync_from_provider(provider, limit=limit)
