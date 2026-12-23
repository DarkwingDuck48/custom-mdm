"""Репозиторий Membership: доступ к данным (SQLAlchemy здесь и только здесь).

Единственная модель — ``MembershipOrm``. ``session`` передаётся явным аргументом;
коммит — снаружи (в логике), здесь только ``flush``.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.models.membership import MembershipOrm
from mdm.shared.common.errors import AlreadyExistsError


class MembershipRepository:
    @classmethod
    async def get_element_memberships(
        cls, session: AsyncSession, element_id: int
    ) -> list[MembershipOrm]:
        """Членства элемента (в каких приложениях он присутствует)."""
        stmt = select(MembershipOrm).where(MembershipOrm.element_id == element_id)
        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def get_application_members(
        cls, session: AsyncSession, app_id: int
    ) -> list[MembershipOrm]:
        """Членства приложения (какие элементы в него входят)."""
        stmt = select(MembershipOrm).where(MembershipOrm.app_id == app_id)
        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def get_application_member_ids(
        cls, session: AsyncSession, app_id: int
    ) -> list[int]:
        """id элементов, входящих в приложение (членство)."""
        stmt = (
            select(MembershipOrm.element_id)
            .where(MembershipOrm.app_id == app_id)
            .order_by(MembershipOrm.element_id)
        )
        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def exists(cls, session: AsyncSession, app_id: int, element_id: int) -> bool:
        """Есть ли членство ``(app_id, element_id)``."""
        stmt = select(MembershipOrm).where(
            MembershipOrm.app_id == app_id, MembershipOrm.element_id == element_id
        )
        return (await session.execute(stmt)).first() is not None

    @classmethod
    async def create(
        cls, session: AsyncSession, app_id: int, element_id: int
    ) -> MembershipOrm:
        """Добавить членство (INSERT + ``flush``, без коммита)."""
        if await cls.exists(session, app_id, element_id):
            raise AlreadyExistsError(
                f"Membership already exists for element {element_id} in app {app_id}"
            )
        membership = MembershipOrm(app_id=app_id, element_id=element_id)
        session.add(membership)
        await session.flush()
        return membership

    @classmethod
    async def delete(cls, session: AsyncSession, app_id: int, element_id: int) -> bool:
        """Удалить членство, если оно есть. ``False`` — членства не было."""
        membership = (
            await session.execute(
                select(MembershipOrm).where(
                    MembershipOrm.app_id == app_id,
                    MembershipOrm.element_id == element_id,
                )
            )
        ).scalar_one_or_none()
        if membership is None:
            return False
        await session.delete(membership)
        return True
