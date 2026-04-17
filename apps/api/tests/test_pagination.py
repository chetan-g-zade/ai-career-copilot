"""
Tests for pagination utilities and dependency parameters.
"""

from __future__ import annotations

import pytest

from app.presentation.dependencies import PaginationParams, SearchParams


class TestPaginationParams:
    def test_default_values(self) -> None:
        p = PaginationParams()
        assert p.page == 1
        assert p.page_size == 20

    def test_offset_page_1(self) -> None:
        p = PaginationParams(page=1, page_size=20)
        assert p.offset == 0

    def test_offset_page_2(self) -> None:
        p = PaginationParams(page=2, page_size=20)
        assert p.offset == 20

    def test_offset_page_3(self) -> None:
        p = PaginationParams(page=3, page_size=10)
        assert p.offset == 20

    def test_limit_returns_page_size(self) -> None:
        p = PaginationParams(page=1, page_size=15)
        assert p.limit == 15

    def test_offset_arithmetic(self) -> None:
        for page in range(1, 8):
            p = PaginationParams(page=page, page_size=25)
            assert p.offset == (page - 1) * 25
            assert p.limit == 25

    def test_large_page(self) -> None:
        p = PaginationParams(page=100, page_size=100)
        assert p.offset == 9900
        assert p.limit == 100


class TestSearchParams:
    def test_default_values(self) -> None:
        s = SearchParams()
        assert s.q is None
        assert s.sort_by is None
        assert s.sort_dir == "desc"
