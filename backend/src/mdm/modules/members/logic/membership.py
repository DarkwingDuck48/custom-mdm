"""Бизнес-логика модуля membership: сценарии работы с элементами (CRUD).

Слой не работает с БД напрямую — только через репозитории. Доменные ошибки
(``NotFoundError``/``AlreadyExistsError``) транслируются в HTTP обработчиками
уровня API.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.repositories.membership import MembershipRepository
from mdm.modules.members.schemas.membership import Membership
from mdm.shared.common.errors import DomainError


class MembershipService:
    @classmethod
    async def get_application_members(
        cls, session: AsyncSession, app_id: int
    ) -> list[Membership]:
        members = await MembershipRepository.get_application_members(session, app_id)

        return [Membership.model_validate(membership) for membership in members]

    @classmethod
    async def get_member_applications(
        cls, session: AsyncSession, element_id: int
    ) -> list[Membership]:
        members = await MembershipRepository.get_element_memberships(
            session, element_id
        )

        return [Membership.model_validate(membership) for membership in members]

    @classmethod
    async def is_member_in_app(
        cls, session: AsyncSession, app_id: int, element_id: int
    ) -> bool:
        return await MembershipRepository.check_application_membership(
            session, app_id, element_id
        )

    @classmethod
    async def add_membership(
        cls, session: AsyncSession, membership: Membership
    ) -> Membership:
        try:
            obj = await MembershipRepository.create(
                session, membership.app_id, membership.element_id
            )
        except Exception as e:
            await session.rollback()
            raise DomainError("Error in adding membership") from e
        return Membership.model_validate(obj)

    @classmethod
    async def delete_membership(cls, session: AsyncSession, membership: Membership):
        await MembershipRepository.delete(
            session, membership.app_id, membership.element_id
        )
        await session.commit()
