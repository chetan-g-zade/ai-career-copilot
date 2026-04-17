"""Base job provider abstraction."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.job.schemas import NormalisedJob


class BaseJobProvider(ABC):
    """
    Abstract base for all job data providers.

    Implementations must return a list of NormalisedJob objects.
    The application service handles deduplication and persistence.
    """

    @abstractmethod
    async def fetch(
        self,
        *,
        keywords: list[str] | None = None,
        location: str | None = None,
        limit: int = 100,
    ) -> list[NormalisedJob]:
        """
        Fetch job listings from this provider.

        Args:
            keywords:  Skill/title keywords to filter by (optional).
            location:  Location filter (optional).
            limit:     Max results to return.

        Returns:
            List of normalised job objects ready for persistence.
        """
        ...

    @property
    @abstractmethod
    def source_name(self) -> str:
        """The JobSource enum value string for this provider."""
        ...
