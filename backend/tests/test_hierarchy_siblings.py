"""``get_siblings`` принимает ``Edge`` и возвращает прочих детей родителя."""

from types import SimpleNamespace
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.logic.hierarchy import HierarchyService
from mdm.modules.members.repositories.hierarchy import HierarchyRepository
from mdm.modules.members.repositories.member import MemberRepository
from mdm.modules.members.schemas.edge import Edge

_SESSION = cast(AsyncSession, object())


async def test_get_siblings_passes_edge_and_returns_children(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    async def fake_get_siblings(
        session: AsyncSession, edge: Edge, app_id: int
    ) -> list[SimpleNamespace]:
        captured["edge"] = edge
        captured["app_id"] = app_id
        return [
            SimpleNamespace(element_id=2, agg_weight=1.0, is_primary=True),
            SimpleNamespace(element_id=3, agg_weight=-1.0, is_primary=False),
        ]

    async def fake_get_by_ids(
        session: AsyncSession, member_ids: list[int]
    ) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(id=2, code="B", description="b"),
            SimpleNamespace(id=3, code="C", description="c"),
        ]

    monkeypatch.setattr(HierarchyRepository, "get_siblings", fake_get_siblings)
    monkeypatch.setattr(MemberRepository, "get_by_ids", fake_get_by_ids)

    edge = Edge(parent_id=1, element_id=9)
    siblings = await HierarchyService.get_siblings(_SESSION, edge, app_id=5)

    # Edge доходит до репозитория целиком (родитель и элемент).
    assert captured["edge"] == edge
    assert captured["app_id"] == 5
    # DTO собираются из рёбер-братьев, порядок — по `code`.
    assert [sibling.code for sibling in siblings] == ["B", "C"]
    assert [sibling.agg_weight for sibling in siblings] == [1.0, -1.0]
    assert [sibling.is_primary for sibling in siblings] == [True, False]
