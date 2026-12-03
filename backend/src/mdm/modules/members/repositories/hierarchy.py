"""Репозиторий Hierarchy: доступ к строкам иерархии (SQLAlchemy здесь и только здесь)."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from mdm.modules.members.models.hierarchy import HierarchyOrm


class HierarchyRepository:
    @classmethod
    async def get_by_id(
        cls, session: AsyncSession, hierarchy_id: int
    ) -> HierarchyOrm | None:
        """Вернет чистый объект БД, без деталей"""
        stmt = select(HierarchyOrm).where(HierarchyOrm.id == hierarchy_id)
        return (await session.execute(stmt)).scalar_one_or_none()

    @classmethod
    async def get_by_id_detailed(
        cls, session: AsyncSession, hierarchy_id: int
    ) -> HierarchyOrm | None:
        """Вернет детализированные объект БД, включая описания элементов"""
        stmt = (
            select(HierarchyOrm)
            .options(
                # Async: связи грузим заранее, иначе lazy-load → MissingGreenlet.
                selectinload(HierarchyOrm.element),
                selectinload(HierarchyOrm.parent),
            )
            .where(HierarchyOrm.id == hierarchy_id)
        )
        return (await session.execute(stmt)).scalar_one_or_none()
