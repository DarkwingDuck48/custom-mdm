"""``HierarchyService.get_roots``: корни = членство приложения минус дети.

Реальная БД не нужна: репозитории подменяются заглушками.
"""

from types import SimpleNamespace
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.logic.hierarchy import HierarchyService
from mdm.modules.members.repositories.hierarchy import HierarchyRepository
from mdm.modules.members.repositories.member import MemberRepository
from mdm.modules.members.repositories.membership import MembershipRepository


def _patch(
    monkeypatch: pytest.MonkeyPatch,
    member_ids: list[int],
    child_ids: list[int],
) -> None:
    async def fake_member_ids(session: AsyncSession, app_id: int) -> list[int]:
        return member_ids

    async def fake_child_ids(session: AsyncSession, app_id: int) -> list[int]:
        return child_ids

    async def fake_get_by_ids(
        session: AsyncSession, ids: list[int]
    ) -> list[SimpleNamespace]:
        return [SimpleNamespace(id=i, code=f"M{i}", description="d") for i in ids]

    monkeypatch.setattr(
        MembershipRepository, "get_application_member_ids", fake_member_ids
    )
    monkeypatch.setattr(HierarchyRepository, "get_child_ids", fake_child_ids)
    monkeypatch.setattr(MemberRepository, "get_by_ids", fake_get_by_ids)


async def test_roots_are_members_minus_children(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Члены {1,2,3,4}, дети {3,4,5} → корни {1,2} (5 — не член).
    _patch(monkeypatch, member_ids=[1, 2, 3, 4], child_ids=[3, 4, 5])

    roots = await HierarchyService.get_roots(cast(AsyncSession, object()), 7)

    assert [root.id for root in roots] == [1, 2]


async def test_root_without_children_is_visible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Основа — членство: корень виден и без детей (это и есть цель перехода).
    _patch(monkeypatch, member_ids=[10], child_ids=[])

    roots = await HierarchyService.get_roots(cast(AsyncSession, object()), 1)

    assert [root.id for root in roots] == [10]
