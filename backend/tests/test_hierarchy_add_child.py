"""``HierarchyService.add_child``: валидации, запись, транзакция и сборка DTO.

Реальная БД не нужна: репозитории и сессия подменяются заглушками.
"""

from types import SimpleNamespace
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.logic.hierarchy import HierarchyService
from mdm.modules.members.repositories.hierarchy import HierarchyRepository
from mdm.modules.members.repositories.member import MemberRepository
from mdm.modules.members.repositories.membership import MembershipRepository
from mdm.modules.members.schemas.edge import Edge
from mdm.modules.members.schemas.hierarchy import AddChild
from mdm.shared.common.errors import (
    AlreadyExistsError,
    InvariantError,
    NotFoundError,
)

# Ребро родителя (grandparent → parent): родим элемент под `element_id == 20`.
_PARENT_EDGE = Edge(parent_id=10, element_id=20)


class _FakeSession:
    """Заглушка сессии: фиксируем ``commit``/``rollback`` (граница — в логике)."""

    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.rolled_back = True


def _child(**overrides: object) -> AddChild:
    kwargs: dict[str, object] = {
        "parent_id": 20,
        "element_id": 30,
        "app_id": 1,
        "agg_weight": 1.0,
        "is_primary": True,
    }
    kwargs.update(overrides)
    return AddChild(**kwargs)  # pyright: ignore[reportArgumentType]


async def _member(session: AsyncSession, member_id: int) -> SimpleNamespace:
    return SimpleNamespace(id=member_id, code="C", description="c")


def _patch_common(
    monkeypatch: pytest.MonkeyPatch,
    *,
    in_app: bool = True,
    has_primary: bool = False,
) -> dict[str, bool]:
    """Заглушить успешные чтения/запись; вернуть флаги вызовов."""
    calls: dict[str, bool] = {}

    async def fake_validate(
        session: AsyncSession, app_id: int, parent_edge: Edge | None
    ) -> None:
        return None

    async def fake_member_in_app(
        session: AsyncSession, app_id: int, element_id: int
    ) -> bool:
        return in_app

    async def fake_has_primary(
        session: AsyncSession, element_id: int, app_id: int
    ) -> bool:
        calls["checked_primary"] = True
        return has_primary

    async def fake_add_child(session: AsyncSession, child: AddChild) -> SimpleNamespace:
        calls["inserted"] = True
        return SimpleNamespace(
            element_id=child.element_id,
            agg_weight=child.agg_weight,
            is_primary=child.is_primary,
        )

    monkeypatch.setattr(HierarchyService, "validate_shared_is_leaf", fake_validate)
    monkeypatch.setattr(MembershipRepository, "exists", fake_member_in_app)
    monkeypatch.setattr(HierarchyRepository, "has_primary_parent", fake_has_primary)
    monkeypatch.setattr(HierarchyRepository, "add_child", fake_add_child)
    # Элемент родителя и элемент-ребёнок «существуют».
    monkeypatch.setattr(MemberRepository, "get_by_id", _member)
    return calls


async def test_returns_child_dto(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _patch_common(monkeypatch)
    session = _FakeSession()

    child = await HierarchyService.add_child(
        cast(AsyncSession, session), _PARENT_EDGE, _child()
    )

    assert (child.id, child.code) == (30, "C")
    assert (child.agg_weight, child.is_primary) == (1.0, True)
    assert calls.get("checked_primary") is True
    assert session.committed is True
    assert session.rolled_back is False


async def test_allows_root_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Корневой родитель (``parent_edge is None``) — добавлять можно."""
    _patch_common(monkeypatch)

    child = await HierarchyService.add_child(
        cast(AsyncSession, _FakeSession()), None, _child()
    )

    assert child.id == 30


async def test_do_commit_false_leaves_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_common(monkeypatch)
    session = _FakeSession()

    await HierarchyService.add_child(
        cast(AsyncSession, session), _PARENT_EDGE, _child(), do_commit=False
    )

    assert session.committed is False
    assert session.rolled_back is False


async def test_rejects_parent_mismatch() -> None:
    with pytest.raises(InvariantError):
        await HierarchyService.add_child(
            cast(AsyncSession, _FakeSession()), _PARENT_EDGE, _child(parent_id=99)
        )


async def test_rejects_missing_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Несуществующий родитель → 404, а не FK-ошибка (500)."""

    async def fake_member(session: AsyncSession, member_id: int) -> None:
        return None

    monkeypatch.setattr(MemberRepository, "get_by_id", fake_member)

    with pytest.raises(NotFoundError):
        await HierarchyService.add_child(
            cast(AsyncSession, _FakeSession()), _PARENT_EDGE, _child()
        )


async def test_rejects_parent_not_in_application(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Инвариант «ребро ⇒ членство»: родитель не входит в приложение."""
    _patch_common(monkeypatch, in_app=False)

    with pytest.raises(InvariantError):
        await HierarchyService.add_child(
            cast(AsyncSession, _FakeSession()), _PARENT_EDGE, _child()
        )


async def test_rejects_child_not_in_application(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Инвариант «ребро ⇒ членство»: ребёнок не входит в приложение."""

    async def fake_member_in_app(
        session: AsyncSession, app_id: int, element_id: int
    ) -> bool:
        return element_id == 20  # родитель — член, ребёнок (30) — нет

    monkeypatch.setattr(MemberRepository, "get_by_id", _member)
    monkeypatch.setattr(MembershipRepository, "exists", fake_member_in_app)

    with pytest.raises(InvariantError):
        await HierarchyService.add_child(
            cast(AsyncSession, _FakeSession()), _PARENT_EDGE, _child()
        )


async def test_rejects_primary_child_under_shared_parent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Инвариант «shared — лист» (FR-2.4): вешать нельзя даже primary-ребёнка."""
    calls: dict[str, bool] = {}

    async def fake_member_in_app(
        session: AsyncSession, app_id: int, element_id: int
    ) -> bool:
        return True

    async def fake_get_edge(
        session: AsyncSession, edge: Edge, app_id: int
    ) -> SimpleNamespace:
        return SimpleNamespace(is_primary=False)

    async def fake_add_child(session: AsyncSession, child: AddChild) -> SimpleNamespace:
        calls["inserted"] = True
        return SimpleNamespace(element_id=child.element_id)

    # Проверка shared — реальная (``get_edge`` отдаёт shared-ребро).
    monkeypatch.setattr(MemberRepository, "get_by_id", _member)
    monkeypatch.setattr(MembershipRepository, "exists", fake_member_in_app)
    monkeypatch.setattr(HierarchyRepository, "get_edge", fake_get_edge)
    monkeypatch.setattr(HierarchyRepository, "add_child", fake_add_child)

    with pytest.raises(InvariantError):
        await HierarchyService.add_child(
            cast(AsyncSession, _FakeSession()), _PARENT_EDGE, _child(is_primary=True)
        )

    assert "inserted" not in calls


async def test_rejects_second_primary_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Второй primary-родитель (FR-7) → конфликт, без попытки вставки."""
    calls: dict[str, bool] = {}

    async def fake_add_child(session: AsyncSession, child: AddChild) -> SimpleNamespace:
        calls["inserted"] = True
        return SimpleNamespace(element_id=child.element_id)

    _patch_common(monkeypatch, has_primary=True)
    monkeypatch.setattr(HierarchyRepository, "add_child", fake_add_child)

    with pytest.raises(AlreadyExistsError):
        await HierarchyService.add_child(
            cast(AsyncSession, _FakeSession()), _PARENT_EDGE, _child(is_primary=True)
        )

    assert "inserted" not in calls


async def test_rolls_back_on_write_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_add_child(session: AsyncSession, child: AddChild) -> SimpleNamespace:
        raise RuntimeError("boom")

    _patch_common(monkeypatch)
    monkeypatch.setattr(HierarchyRepository, "add_child", fake_add_child)

    session = _FakeSession()
    with pytest.raises(RuntimeError):
        await HierarchyService.add_child(
            cast(AsyncSession, session), _PARENT_EDGE, _child()
        )

    assert session.rolled_back is True
    assert session.committed is False
