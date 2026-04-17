"""
Matches router.

Endpoints:
    POST /api/v1/matches/run           — score all jobs against active resume
    GET  /api/v1/matches               — ranked match dashboard
    GET  /api/v1/matches/{id}/skill-gap — on-demand skill gap + learning roadmap
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.match.schemas import (
    MatchListResponse,
    RunMatchResponse,
    SkillGapResponse,
)
from app.application.match.service import MatchService
from app.infrastructure.database import get_db
from app.presentation.dependencies import CurrentUser

router = APIRouter(prefix="/api/v1/matches", tags=["Matches"])


@router.post(
    "/run",
    response_model=RunMatchResponse,
    summary="Run job matching against active resume",
    description=(
        "Scores all active jobs against your current resume using AI. "
        "Stores top 50 results. Re-running overwrites previous scores. "
        "Requires a successfully parsed resume and synced jobs."
    ),
)
async def run_matching(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> RunMatchResponse:
    service = MatchService(db)
    return await service.run_scoring(current_user.id)


@router.get(
    "",
    response_model=MatchListResponse,
    summary="Get ranked job matches",
    description="Returns your AI-scored job matches ranked by fit score.",
)
async def list_matches(
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    min_score: int = Query(default=0, ge=0, le=100, description="Minimum match score filter"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
) -> MatchListResponse:
    service = MatchService(db)
    return await service.list_matches(
        current_user.id,
        min_score=min_score,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{match_id}/skill-gap",
    response_model=SkillGapResponse,
    summary="Get skill gap analysis for a match",
    description=(
        "Returns a detailed skill gap analysis and personalised learning roadmap "
        "for a specific job match. Results are cached for 1 hour."
    ),
)
async def get_skill_gap(
    match_id: uuid.UUID,
    current_user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> SkillGapResponse:
    service = MatchService(db)
    return await service.get_skill_gap(match_id, current_user.id)
