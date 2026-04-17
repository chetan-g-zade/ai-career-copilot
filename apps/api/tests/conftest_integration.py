"""
Integration test configuration.

These tests require a running PostgreSQL and Redis instance.
Run inside Docker: make test

For unit tests only (no infrastructure):
    pytest tests/ -m "not integration"

For integration tests (requires Docker):
    pytest tests/ -m "integration"

Markers defined here so pytest recognizes them without warnings.
"""

from __future__ import annotations

import os

import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: marks tests that require a live DB and Redis (deselect with -m 'not integration')",
    )
    config.addinivalue_line(
        "markers",
        "slow: marks tests that are slow to run",
    )


def pytest_collection_modifyitems(
    config: pytest.Config,
    items: list[pytest.Item],
) -> None:
    """
    Auto-skip integration tests when running outside Docker.

    Detects Docker by checking if DATABASE_URL points to a container
    hostname (postgres) rather than localhost.
    """
    db_url = os.getenv("DATABASE_URL", "")
    running_in_docker = "postgres:" in db_url or os.getenv("RUNNING_IN_DOCKER") == "1"

    if not running_in_docker:
        skip_integration = pytest.mark.skip(
            reason="Integration tests require Docker. Run: make test"
        )
        for item in items:
            if "integration" in item.keywords:
                item.add_marker(skip_integration)
            # Also skip tests in files that require DB (conftest fixtures)
            if item.fspath.basename in ("test_auth.py", "test_health.py"):
                item.add_marker(
                    pytest.mark.skip(
                        reason="Requires live PostgreSQL. Run: make test"
                    )
                )
