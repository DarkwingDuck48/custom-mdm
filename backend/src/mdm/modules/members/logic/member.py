"""Бизнес-логика модуля members: сценарии работы с элементами (CRUD).

Слой не работает с БД напрямую — только через репозитории. Доменные ошибки
(``NotFoundError``/``AlreadyExistsError``) транслируются в HTTP обработчиками
уровня API.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.repositories.member import MemberRepository
from mdm.modules.members.repositories.membership import MembershipRepository
from mdm.modules.members.schemas.member import CreateMember, GetMember, UpdateMember
from mdm.shared.common.errors import AlreadyExistsError, NotFoundError


class MemberService:
    @classmethod
    async def get(cls, session: AsyncSession, member_id: int) -> GetMember:
        member = await MemberRepository.get_by_id(session, member_id)
        if member is None:
            raise NotFoundError(f"Member {member_id} not found")
        return GetMember.model_validate(member)

    @classmethod
    async def get_all(
        cls, session: AsyncSession, *, limit: int = 100, offset: int = 0
    ) -> list[GetMember]:
        members = await MemberRepository.get_all(session, limit=limit, offset=offset)
        return [GetMember.model_validate(member) for member in members]

    @classmethod
    async def create(cls, session: AsyncSession, data: CreateMember) -> GetMember:
        """Создать элемент и включить его в приложения (минимум одно).

        Элемент обязан входить хотя бы в одно приложение (``app_ids`` непустой —
        гарантировано схемой ``CreateMember``). Элемент и членства создаются в
        одной транзакции; при ошибке — откат.
        """
        if await MemberRepository.get_by_code(session, data.code) is not None:
            raise AlreadyExistsError(f"Member with code '{data.code}' already exists")

        try:
            member = await MemberRepository.create(
                session, code=data.code, description=data.description
            )
            for app_id in dict.fromkeys(data.app_ids):
                await MembershipRepository.create(session, app_id, member.id)
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        return GetMember.model_validate(member)

    @classmethod
    async def update(
        cls, session: AsyncSession, member_id: int, data: UpdateMember
    ) -> GetMember:
        """Обновить элемент (коммит — здесь; при ошибке откат)."""
        try:
            member = await MemberRepository.update(
                session, member_id, code=data.code, description=data.description
            )
            if member is None:
                raise NotFoundError(f"Member {member_id} not found")
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        return GetMember.model_validate(member)

    @classmethod
    async def delete(cls, session: AsyncSession, member_id: int) -> None:
        """Удалить элемент (коммит — здесь; при ошибке откат)."""
        try:
            deleted = await MemberRepository.delete(session, member_id)
            if not deleted:
                raise NotFoundError(f"Member {member_id} not found")
            await session.commit()
        except Exception:
            await session.rollback()
            raise
