"""``MemberService.create``: элемент обязан входить хотя бы в одно приложение.

Реальная БД не нужна: репозитории и сессия подменяются заглушками.
"""

from types import SimpleNamespace
from typing import cast

import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.logic.member import MemberService
from mdm.modules.members.repositories.member import MemberRepository
from mdm.modules.members.repositories.membership import MembershipRepository
from mdm.modules.members.schemas.member import CreateMember, UpdateMember
from mdm.shared.common.errors import AlreadyExistsError, NotFoundError


class _FakeSession:
    """Заглушка сессии: фиксируем ``commit``/``rollback``."""

    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.rolled_back = True


def test_create_requires_at_least_one_app() -> None:
    with pytest.raises(ValidationError):
        CreateMember(code="X", description="d", app_ids=[])


async def test_create_adds_unique_memberships_and_commits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[int, int]] = []

    async def fake_get_by_code(session: AsyncSession, code: str) -> None:
        return None

    async def fake_create(
        session: AsyncSession, *, code: str, description: str
    ) -> SimpleNamespace:
        return SimpleNamespace(id=5, code=code, description=description)

    async def fake_membership_create(
        session: AsyncSession, app_id: int, element_id: int
    ) -> SimpleNamespace:
        calls.append((app_id, element_id))
        return SimpleNamespace(app_id=app_id, element_id=element_id)

    monkeypatch.setattr(MemberRepository, "get_by_code", fake_get_by_code)
    monkeypatch.setattr(MemberRepository, "create", fake_create)
    monkeypatch.setattr(MembershipRepository, "create", fake_membership_create)

    session = _FakeSession()
    result = await MemberService.create(
        cast(AsyncSession, session),
        CreateMember(code="X", description="d", app_ids=[1, 2, 1]),
    )

    assert result.id == 5
    assert calls == [(1, 5), (2, 5)]  # дубли app_id убраны, member_id проставлен
    assert session.committed is True
    assert session.rolled_back is False


async def test_create_already_exists(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_get_by_code(session: AsyncSession, code: str) -> SimpleNamespace:
        return SimpleNamespace(id=1)

    monkeypatch.setattr(MemberRepository, "get_by_code", fake_get_by_code)

    with pytest.raises(AlreadyExistsError):
        await MemberService.create(
            cast(AsyncSession, _FakeSession()),
            CreateMember(code="X", description="d", app_ids=[1]),
        )


async def test_create_rolls_back_on_membership_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_get_by_code(session: AsyncSession, code: str) -> None:
        return None

    async def fake_create(
        session: AsyncSession, *, code: str, description: str
    ) -> SimpleNamespace:
        return SimpleNamespace(id=5, code=code, description=description)

    async def fake_membership_create(
        session: AsyncSession, app_id: int, element_id: int
    ) -> SimpleNamespace:
        raise RuntimeError("boom")

    monkeypatch.setattr(MemberRepository, "get_by_code", fake_get_by_code)
    monkeypatch.setattr(MemberRepository, "create", fake_create)
    monkeypatch.setattr(MembershipRepository, "create", fake_membership_create)

    session = _FakeSession()
    with pytest.raises(RuntimeError):
        await MemberService.create(
            cast(AsyncSession, session),
            CreateMember(code="X", description="d", app_ids=[1]),
        )

    # Сбой на членстве → откат всей транзакции (элемент не сохраняется).
    assert session.rolled_back is True
    assert session.committed is False


async def test_update_commits(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_update(
        session: AsyncSession,
        member_id: int,
        *,
        code: str | None = None,
        description: str | None = None,
    ) -> SimpleNamespace:
        return SimpleNamespace(id=member_id, code=code or "c", description="d")

    monkeypatch.setattr(MemberRepository, "update", fake_update)

    session = _FakeSession()
    result = await MemberService.update(
        cast(AsyncSession, session), 7, UpdateMember(code="N")
    )

    assert result.id == 7
    assert session.committed is True
    assert session.rolled_back is False


async def test_update_not_found_rolls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_update(
        session: AsyncSession,
        member_id: int,
        *,
        code: str | None = None,
        description: str | None = None,
    ) -> None:
        return None

    monkeypatch.setattr(MemberRepository, "update", fake_update)

    session = _FakeSession()
    with pytest.raises(NotFoundError):
        await MemberService.update(cast(AsyncSession, session), 7, UpdateMember())

    assert session.rolled_back is True
    assert session.committed is False


async def test_delete_commits(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_delete(session: AsyncSession, member_id: int) -> bool:
        return True

    monkeypatch.setattr(MemberRepository, "delete", fake_delete)

    session = _FakeSession()
    await MemberService.delete(cast(AsyncSession, session), 7)

    assert session.committed is True


async def test_delete_not_found_rolls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_delete(session: AsyncSession, member_id: int) -> bool:
        return False

    monkeypatch.setattr(MemberRepository, "delete", fake_delete)

    session = _FakeSession()
    with pytest.raises(NotFoundError):
        await MemberService.delete(cast(AsyncSession, session), 7)

    assert session.rolled_back is True
