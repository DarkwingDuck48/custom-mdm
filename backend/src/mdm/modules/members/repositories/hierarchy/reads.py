"""Прямые выборки по рёбрам иерархии (SQLAlchemy здесь и только здесь).

Функции-модуля без состояния: ``session`` передаётся явным аргументом, ORM —
только ``HierarchyOrm``. Рекурсивные обходы (``WITH RECURSIVE``) — в модуле
``traversal``. Публичный вход — фасад ``HierarchyRepository`` (см. ``__init__``).
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from mdm.modules.members.models.hierarchy import HierarchyOrm
from mdm.modules.members.schemas.edge import Edge


async def get_by_id(session: AsyncSession, hierarchy_id: int) -> HierarchyOrm | None:
    """Вернет чистый объект БД, без деталей"""
    stmt = select(HierarchyOrm).where(HierarchyOrm.id == hierarchy_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_edge(
    session: AsyncSession, edge: Edge, app_id: int
) -> HierarchyOrm | None:
    """Ребро по паре концов (``edge.parent_id -> edge.element_id``) в приложении.

    Ключ уникален (``UniqueConstraint(app_id, element_id, parent_id)``), поэтому
    возвращается не более одной строки. Пусто — ребра нет (например, корень).
    """
    stmt = select(HierarchyOrm).where(
        HierarchyOrm.parent_id == edge.parent_id,
        HierarchyOrm.element_id == edge.element_id,
        HierarchyOrm.app_id == app_id,
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_by_id_detailed(
    session: AsyncSession, hierarchy_id: int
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


async def get_children(
    session: AsyncSession, parent_id: int, app_id: int
) -> list[HierarchyOrm]:
    """Прямые дети узла `parent_id` — строки рёбер (parent→child) в приложении.

    Итоговый порядок (по ``code``) задаёт слой логики; здесь ``element_id`` —
    лишь для воспроизводимости «сырого» списка.
    """
    stmt = (
        select(HierarchyOrm)
        .where(HierarchyOrm.parent_id == parent_id, HierarchyOrm.app_id == app_id)
        .order_by(HierarchyOrm.element_id)
    )
    return list((await session.execute(stmt)).scalars().all())


async def get_children_bulk(
    session: AsyncSession, parent_ids: list[int], app_id: int
) -> list[HierarchyOrm]:
    """Дети для пачки родителей (анти-N+1): рёбра с ``parent_id`` из списка."""
    if not parent_ids:
        return []
    stmt = (
        select(HierarchyOrm)
        .where(
            HierarchyOrm.parent_id.in_(parent_ids),
            HierarchyOrm.app_id == app_id,
        )
        .order_by(HierarchyOrm.parent_id, HierarchyOrm.element_id)
    )
    return list((await session.execute(stmt)).scalars().all())


async def get_parents(
    session: AsyncSession, element_id: int, app_id: int
) -> list[HierarchyOrm]:
    """Родители для элемента в приложении"""
    stmt = (
        select(HierarchyOrm)
        .where(HierarchyOrm.element_id == element_id, HierarchyOrm.app_id == app_id)
        .order_by(HierarchyOrm.parent_id)
    )
    return list((await session.execute(stmt)).scalars().all())


async def get_child_ids(session: AsyncSession, app_id: int) -> list[int]:
    """id всех элементов-детей приложения: ``element_id`` рёбер с данным ``app_id``.

    Нужен слою логики для вычисления корней (членство приложения минус множество
    детей — см. ``HierarchyService.get_roots``). Возвращаются только id; элементы
    подгружает слой логики.
    """
    stmt = (
        select(HierarchyOrm.element_id)
        .where(HierarchyOrm.app_id == app_id)
        .distinct()
        .order_by(HierarchyOrm.element_id)
    )
    return list((await session.execute(stmt)).scalars().all())


async def get_siblings(
    session: AsyncSession, edge: Edge, app_id: int
) -> list[HierarchyOrm]:
    """Рёбра братьев — других детей узла `edge.parent_id` в приложении.

    Ребёнок ``edge.element_id`` исключается; ``app_id`` обязателен, т.к.
    shared-элемент может быть родителем в нескольких приложениях. Итоговый
    порядок (по ``code``) задаёт слой логики.
    """
    stmt = (
        select(HierarchyOrm)
        .where(
            HierarchyOrm.parent_id == edge.parent_id,
            HierarchyOrm.app_id == app_id,
            HierarchyOrm.element_id != edge.element_id,
        )
        .order_by(HierarchyOrm.element_id)
    )
    return list((await session.execute(stmt)).scalars().all())


async def has_children(session: AsyncSession, element_id: int, app_id: int) -> bool:
    """Есть ли у узла `element_id` хотя бы один ребёнок в приложении.

    Проверка существования через ``LIMIT 1`` (не ``one_or_none`` — у узла
    может быть много детей, а нужен лишь факт наличия).
    """
    stmt = (
        select(HierarchyOrm.id)
        .where(HierarchyOrm.parent_id == element_id, HierarchyOrm.app_id == app_id)
        .limit(1)
    )
    return (await session.execute(stmt)).first() is not None


async def has_primary_parent(
    session: AsyncSession, element_id: int, app_id: int
) -> bool:
    """Есть ли у элемента primary-родитель в приложении.

    Частичный уникальный индекс ``uq_hierarchy_element_primary`` допускает не
    более одного primary-родителя на ``(app_id, element_id)``. Проверка — перед
    вставкой primary-ребра, чтобы отдать доменную ошибку вместо ``IntegrityError``
    (проверка существования через ``LIMIT 1``, как в ``has_children``).
    """
    stmt = (
        select(HierarchyOrm.id)
        .where(
            HierarchyOrm.element_id == element_id,
            HierarchyOrm.app_id == app_id,
            HierarchyOrm.is_primary.is_(True),
        )
        .limit(1)
    )
    return (await session.execute(stmt)).first() is not None
