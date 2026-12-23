"""Репозиторий Member: доступ к данным (SQLAlchemy здесь и только здесь)."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.models.member import MemberOrm


class MemberRepository:
    @classmethod
    async def get_by_id(cls, session: AsyncSession, member_id: int) -> MemberOrm | None:
        stmt = select(MemberOrm).where(MemberOrm.id == member_id)
        return (await session.execute(stmt)).scalar_one_or_none()

    @classmethod
    async def get_by_code(cls, session: AsyncSession, code: str) -> MemberOrm | None:
        stmt = select(MemberOrm).where(MemberOrm.code == code)
        return (await session.execute(stmt)).scalar_one_or_none()

    @classmethod
    async def get_by_ids(
        cls, session: AsyncSession, member_ids: list[int]
    ) -> list[MemberOrm]:
        """Элементы по списку id (порядок не гарантируется)."""
        if not member_ids:
            return []
        stmt = select(MemberOrm).where(MemberOrm.id.in_(member_ids))
        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def get_all(
        cls, session: AsyncSession, *, limit: int = 100, offset: int = 0
    ) -> list[MemberOrm]:
        stmt = select(MemberOrm).order_by(MemberOrm.id).limit(limit).offset(offset)
        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def create(
        cls, session: AsyncSession, *, code: str, description: str
    ) -> MemberOrm:
        """Добавить элемент (INSERT + ``flush``, без коммита).

        Коммит — на стороне вызывающего: создание элемента и его членств должно
        быть одной транзакцией (см. ``MemberService.create``).
        """
        member = MemberOrm(code=code, description=description)
        session.add(member)
        await session.flush()
        return member

    @classmethod
    async def update(
        cls,
        session: AsyncSession,
        member_id: int,
        *,
        code: str | None = None,
        description: str | None = None,
    ) -> MemberOrm | None:
        member = await cls.get_by_id(session, member_id)
        if member is None:
            return None

        if code is not None:
            member.code = code
        if description is not None:
            member.description = description

        await session.flush()
        return member

    @classmethod
    async def delete(cls, session: AsyncSession, member_id: int) -> bool:
        member = await cls.get_by_id(session, member_id)
        if member is None:
            return False

        await session.delete(member)
        await session.flush()
        return True
