from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.models.membership import MembershipOrm
from mdm.shared.common.errors import AlreadyExistsError


class MembershipRepository:
    @classmethod
    async def get_element_memberships(
        cls, session: AsyncSession, element_id: int
    ) -> list[MembershipOrm]:
        stmt = select(MembershipOrm).where(MembershipOrm.element_id == element_id)
        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def get_application_members(
        cls, session: AsyncSession, app_id: int
    ) -> list[MembershipOrm]:
        stmt = select(MembershipOrm).where(MembershipOrm.app_id == app_id)
        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def check_application_membership(
        cls, session: AsyncSession, app_id: int, element_id: int
    ) -> bool:
        stmt = select(MembershipOrm).where(
            MembershipOrm.app_id == app_id, MembershipOrm.element_id == element_id
        )
        result = (await session.execute(stmt)).scalar_one_or_none()

        return result is None

    @classmethod
    async def create(
        cls, session: AsyncSession, app_id: int, element_id: int
    ) -> MembershipOrm:
        if await cls.check_application_membership(session, app_id, element_id):
            raise AlreadyExistsError(f"Membership exist for {element_id} in {app_id}")
        membership = MembershipOrm(app_id=app_id, element_id=element_id)
        session.add(membership)
        await session.flush()
        return membership

    @classmethod
    async def delete(cls, session: AsyncSession, app_id: int, element_id: int):
        """Удаление членства элемента в приложении. Не обрабатываем ситуацию, если элемента нет в приложении"""
        if await cls.check_application_membership(session, app_id, element_id):
            membership = MembershipOrm(app_id=app_id, element_id=element_id)
            await session.delete(membership)
