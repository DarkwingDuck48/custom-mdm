"""HTTP-контракт ``POST /members``: элемент создаётся минимум с одним приложением.

Проверяется на уровне HTTP (ASGI), без реальной БД: зависимость сессии и
репозитории подменяются.
"""

from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient

from mdm.main import app
from mdm.modules.members.repositories.member import MemberRepository
from mdm.modules.members.repositories.membership import MembershipRepository
from mdm.platform.db import get_session


class _FakeSession:
    """Сессия: ``MemberService.create`` зовёт только ``commit``/``rollback``."""

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None


async def _override_session():
    yield _FakeSession()


def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def test_create_member_without_app_ids_is_rejected() -> None:
    app.dependency_overrides[get_session] = _override_session
    try:
        async with _client() as client:
            response = await client.post(
                "/api/members", json={"code": "X", "description": "d"}
            )
        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()


async def test_create_member_creates_memberships(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[int, int]] = []

    async def fake_get_by_code(session: object, code: str) -> None:
        return None

    async def fake_create(
        session: object, *, code: str, description: str
    ) -> SimpleNamespace:
        return SimpleNamespace(id=5, code=code, description=description)

    async def fake_membership_create(
        session: object, app_id: int, element_id: int
    ) -> SimpleNamespace:
        calls.append((app_id, element_id))
        return SimpleNamespace(app_id=app_id, element_id=element_id)

    monkeypatch.setattr(MemberRepository, "get_by_code", fake_get_by_code)
    monkeypatch.setattr(MemberRepository, "create", fake_create)
    monkeypatch.setattr(MembershipRepository, "create", fake_membership_create)

    app.dependency_overrides[get_session] = _override_session
    try:
        async with _client() as client:
            response = await client.post(
                "/api/members",
                json={"code": "X", "description": "d", "app_ids": [1, 2]},
            )
        assert response.status_code == 201
        assert response.json() == {"id": 5, "code": "X", "description": "d"}
        assert calls == [(1, 5), (2, 5)]
    finally:
        app.dependency_overrides.clear()
