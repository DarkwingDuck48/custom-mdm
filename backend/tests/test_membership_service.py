"""``MembershipService``: транзакция, семантика ``exists`` и доменные ошибки.

Реальная БД не нужна: репозиторий и сессия подменяются заглушками.
"""

from types import SimpleNamespace
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.logic.membership import MembershipService
from mdm.modules.members.repositories.member import MemberRepository
from mdm.modules.members.repositories.membership import MembershipRepository
from mdm.modules.members.schemas.membership import Membership
from mdm.shared.common.errors import AlreadyExistsError


class _FakeSession:
    """Заглушка сессии: фиксируем ``commit``/``rollback`` (граница — в логике)."""

    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.rolled_back = True


_MEMBERSHIP = Membership(app_id=1, element_id=30)


async def test_add_membership_commits(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_create(
        session: AsyncSession, app_id: int, element_id: int
    ) -> SimpleNamespace:
        return SimpleNamespace(app_id=app_id, element_id=element_id)

    monkeypatch.setattr(MembershipRepository, "create", fake_create)

    session = _FakeSession()
    result = await MembershipService.add_membership(
        cast(AsyncSession, session), _MEMBERSHIP
    )

    assert (result.app_id, result.element_id) == (1, 30)
    assert session.committed is True
    assert session.rolled_back is False


async def test_add_membership_do_commit_false(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_create(
        session: AsyncSession, app_id: int, element_id: int
    ) -> SimpleNamespace:
        return SimpleNamespace(app_id=app_id, element_id=element_id)

    monkeypatch.setattr(MembershipRepository, "create", fake_create)

    session = _FakeSession()
    await MembershipService.add_membership(
        cast(AsyncSession, session), _MEMBERSHIP, do_commit=False
    )

    assert session.committed is False
    assert session.rolled_back is False


async def test_add_membership_propagates_domain_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_create(
        session: AsyncSession, app_id: int, element_id: int
    ) -> SimpleNamespace:
        raise AlreadyExistsError("dup")

    monkeypatch.setattr(MembershipRepository, "create", fake_create)

    session = _FakeSession()
    with pytest.raises(AlreadyExistsError):
        await MembershipService.add_membership(cast(AsyncSession, session), _MEMBERSHIP)

    # Доменная ошибка не подменяется; своя транзакция откатывается.
    assert session.rolled_back is True
    assert session.committed is False


async def test_is_member_in_app_returns_repo_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_exists(session: AsyncSession, app_id: int, element_id: int) -> bool:
        return True

    monkeypatch.setattr(MembershipRepository, "exists", fake_exists)

    assert await MembershipService.is_member_in_app(cast(AsyncSession, object()), 1, 30)


async def test_delete_membership_commits(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_delete(session: AsyncSession, app_id: int, element_id: int) -> bool:
        return True

    monkeypatch.setattr(MembershipRepository, "delete", fake_delete)

    session = _FakeSession()
    await MembershipService.delete_membership(cast(AsyncSession, session), _MEMBERSHIP)

    assert session.committed is True


async def test_get_application_members_expanded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_member_ids(session: AsyncSession, app_id: int) -> list[int]:
        return [2, 1]

    async def fake_get_by_ids(
        session: AsyncSession, ids: list[int]
    ) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(id=1, code="A", description="a"),
            SimpleNamespace(id=2, code="B", description="b"),
        ]

    monkeypatch.setattr(
        MembershipRepository, "get_application_member_ids", fake_member_ids
    )
    monkeypatch.setattr(MemberRepository, "get_by_ids", fake_get_by_ids)

    members = await MembershipService.get_application_members(
        cast(AsyncSession, object()), 1
    )

    # Развёрнутые элементы, порядок — по `code`.
    assert [member.code for member in members] == ["A", "B"]
