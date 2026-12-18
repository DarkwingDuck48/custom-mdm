from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.models.membership import MembershipOrm


class MembershipRepository:
    @classmethod
    async def get_element_membership(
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
