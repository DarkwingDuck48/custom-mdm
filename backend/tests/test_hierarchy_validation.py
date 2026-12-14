"""Инвариант «shared — лист» и схема ребра ``Edge`` (без реальной БД)."""

from types import SimpleNamespace
from typing import cast

import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.logic.hierarchy import HierarchyService
from mdm.modules.members.repositories.hierarchy import HierarchyRepository
from mdm.modules.members.schemas.edge import Edge
from mdm.shared.common.errors import InvariantError

# Сессия не используется: репозиторий подменяется monkeypatch-ем.
_SESSION = cast(AsyncSession, object())

# Ребро родителя (grandparent → parent), под которое добавляем элемент.
_PARENT_EDGE = Edge(parent_id=10, element_id=20)


async def test_allows_primary_parent_edge(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get_edge(session: AsyncSession, edge: Edge, app_id: int):
        return SimpleNamespace(is_primary=True)

    monkeypatch.setattr(HierarchyRepository, "get_edge", fake_get_edge)

    # Ребро родителя — primary: добавлять можно.
    await HierarchyService.validate_shared_is_leaf(_SESSION, 1, _PARENT_EDGE)


async def test_allows_missing_parent_edge(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get_edge(session: AsyncSession, edge: Edge, app_id: int):
        return None  # например, родитель — корень (нет входящего ребра)

    monkeypatch.setattr(HierarchyRepository, "get_edge", fake_get_edge)

    await HierarchyService.validate_shared_is_leaf(_SESSION, 1, _PARENT_EDGE)


async def test_rejects_shared_parent_edge(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get_edge(session: AsyncSession, edge: Edge, app_id: int):
        return SimpleNamespace(is_primary=False)

    monkeypatch.setattr(HierarchyRepository, "get_edge", fake_get_edge)

    with pytest.raises(InvariantError):
        await HierarchyService.validate_shared_is_leaf(_SESSION, 1, _PARENT_EDGE)


def test_edge_is_frozen() -> None:
    edge = Edge(parent_id=1, element_id=2)
    with pytest.raises(ValidationError):
        edge.parent_id = 5  # type: ignore[misc]


def test_edge_carries_endpoints_only() -> None:
    assert set(Edge.model_fields) == {"parent_id", "element_id"}
