"""Бизнес-логика модуля members: членство элемента в приложении.

Слой не работает с БД напрямую — только через репозитории. Границу транзакции
держит логика (как в ``HierarchyService.add_child``): репозиторий делает только
``flush``, коммит/откат — здесь, по флагу ``do_commit``. Доменные ошибки
(``AlreadyExistsError``) пробрасываются без подмены — их транслирует API.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.repositories.member import MemberRepository
from mdm.modules.members.repositories.membership import MembershipRepository
from mdm.modules.members.schemas.member import GetMember
from mdm.modules.members.schemas.membership import Membership


class MembershipService:
    @classmethod
    async def get_application_members(
        cls, session: AsyncSession, app_id: int
    ) -> list[GetMember]:
        """Элементы приложения (развёрнутые), порядок — по `code`."""
        member_ids = await MembershipRepository.get_application_member_ids(
            session, app_id
        )
        members = await MemberRepository.get_by_ids(session, member_ids)
        by_id = {member.id: member for member in members}
        return sorted(
            (
                GetMember.model_validate(by_id[member_id])
                for member_id in member_ids
                if member_id in by_id
            ),
            key=lambda member: member.code,
        )

    @classmethod
    async def get_member_applications(
        cls, session: AsyncSession, element_id: int
    ) -> list[Membership]:
        """Приложения элемента (в каких приложениях он присутствует)."""
        memberships = await MembershipRepository.get_element_memberships(
            session, element_id
        )
        return [Membership.model_validate(membership) for membership in memberships]

    @classmethod
    async def is_member_in_app(
        cls, session: AsyncSession, app_id: int, element_id: int
    ) -> bool:
        """Присутствует ли элемент в приложении."""
        return await MembershipRepository.exists(session, app_id, element_id)

    @classmethod
    async def add_membership(
        cls, session: AsyncSession, membership: Membership, *, do_commit: bool = True
    ) -> Membership:
        """Добавить членство; при ошибке — ``rollback`` и проброс (без подмены)."""
        try:
            obj = await MembershipRepository.create(
                session, membership.app_id, membership.element_id
            )
            if do_commit:
                await session.commit()
        except Exception:
            if do_commit:
                await session.rollback()
            raise
        return Membership.model_validate(obj)

    @classmethod
    async def delete_membership(
        cls, session: AsyncSession, membership: Membership, *, do_commit: bool = True
    ) -> None:
        """Удалить членство, если оно есть (отсутствие — не ошибка)."""
        try:
            await MembershipRepository.delete(
                session, membership.app_id, membership.element_id
            )
            if do_commit:
                await session.commit()
        except Exception:
            if do_commit:
                await session.rollback()
            raise
