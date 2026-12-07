"""Репозиторий Hierarchy: доступ к строкам иерархии (SQLAlchemy здесь и только здесь).

Один репозиторий — **одна модель** (``HierarchyOrm``). Рекурсивные обходы
(``WITH RECURSIVE``) строятся здесь, но возвращают только «сырые» id и глубины;
объединение с данными других моделей (``Member``) — задача слоя логики.
"""

from sqlalchemy import CTE, Integer, distinct, func, literal, select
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

    @classmethod
    async def get_children(
        cls, session: AsyncSession, parent_id: int, app_id: int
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

    @classmethod
    async def get_children_bulk(
        cls, session: AsyncSession, parent_ids: list[int], app_id: int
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

    @classmethod
    async def get_parents(
        cls, session: AsyncSession, element_id: int, app_id: int
    ) -> list[HierarchyOrm]:
        """Родители для элемента в приложении"""
        stmt = (
            select(HierarchyOrm)
            .where(HierarchyOrm.element_id == element_id, HierarchyOrm.app_id == app_id)
            .order_by(HierarchyOrm.parent_id)
        )
        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    def _descendants_cte(
        cls,
        parent_id: int,
        app_id: int,
        *,
        max_depth: int | None = None,
        primary_only: bool = False,
    ) -> CTE:
        """Рекурсивный CTE «все потомки узла» (обход вниз по ``parent_id``).

        Колонки: ``member_id`` (потомок) и ``depth`` (1 — прямые дети).

        ``max_depth`` ограничивает глубину спуска; ``primary_only`` учитывает
        только рёбра ``is_primary`` (даёт древовидный обход без дублей, когда
        у элемента несколько родителей — «shared»).
        """
        # Якорь — прямые дети искомого узла.
        anchor = select(
            HierarchyOrm.element_id.label("member_id"),
            literal(1, Integer).label("depth"),
            HierarchyOrm.is_primary.label("is_primary"),
        ).where(HierarchyOrm.parent_id == parent_id, HierarchyOrm.app_id == app_id)
        if primary_only:
            anchor = anchor.where(HierarchyOrm.is_primary.is_(True))

        cte = anchor.cte("descendants", recursive=True)

        # Рекурсивный шаг — дети уже найденных узлов.
        step = select(
            HierarchyOrm.element_id,
            (cte.c.depth + 1).label("depth"),
            HierarchyOrm.is_primary.label("is_primary"),
        ).where(
            HierarchyOrm.parent_id == cte.c.member_id, HierarchyOrm.app_id == app_id
        )
        if primary_only:
            step = step.where(HierarchyOrm.is_primary.is_(True))
        if max_depth is not None:
            step = step.where(cte.c.depth < max_depth)

        return cte.union_all(step)

    @classmethod
    def _subtree_edges_cte(
        cls,
        parent_id: int,
        app_id: int,
        *,
        max_depth: int | None = None,
        primary_only: bool = False,
    ) -> CTE:
        """Рекурсивный CTE «рёбра поддерева» (обход вниз по ``parent_id``).

        Колонки: ``parent_id`` и ``element_id`` (само ребро) и ``depth`` (1 — рёбра
        от искомого узла к его прямым детям). Возвращает **все рёбра** внутри
        поддерева — то, чего не даёт ``_descendants_cte`` (там нет связи с
        родителем), и из чего слой логики собирает вложенное дерево.

        ``max_depth`` ограничивает глубину спуска; ``primary_only`` учитывает
        только рёбра ``is_primary``.
        """
        # Якорь — рёбра от искомого узла к его прямым детям.
        anchor = select(
            HierarchyOrm.parent_id.label("parent_id"),
            HierarchyOrm.element_id.label("element_id"),
            literal(1, Integer).label("depth"),
        ).where(HierarchyOrm.parent_id == parent_id, HierarchyOrm.app_id == app_id)
        if primary_only:
            anchor = anchor.where(HierarchyOrm.is_primary.is_(True))

        cte = anchor.cte("subtree_edges", recursive=True)

        # Рекурсивный шаг — рёбра от уже найденных детей к их детям.
        step = select(
            HierarchyOrm.parent_id,
            HierarchyOrm.element_id,
            (cte.c.depth + 1).label("depth"),
        ).where(
            HierarchyOrm.parent_id == cte.c.element_id, HierarchyOrm.app_id == app_id
        )
        if primary_only:
            step = step.where(HierarchyOrm.is_primary.is_(True))
        if max_depth is not None:
            step = step.where(cte.c.depth < max_depth)

        return cte.union_all(step)

    @classmethod
    async def get_descendants(
        cls,
        session: AsyncSession,
        parent_id: int,
        app_id: int,
        *,
        max_depth: int | None = None,
        primary_only: bool = False,
    ) -> list[tuple[int, int, bool]]:
        """Потомки узла `parent_id`: ``[(member_id, depth, is_primary), ...]``.

        Спуск по ``parent_id`` (ребро parent → element). Глубина 1 — прямые дети;
        ``is_primary`` — признак primary-ребра, которым узел привязан к родителю.
        """
        cte = cls._descendants_cte(
            parent_id, app_id, max_depth=max_depth, primary_only=primary_only
        )
        stmt = select(cte.c.member_id, cte.c.depth, cte.c.is_primary).order_by(
            cte.c.depth, cte.c.member_id
        )
        rows = (await session.execute(stmt)).all()
        return [(member_id, depth, is_primary) for member_id, depth, is_primary in rows]

    @classmethod
    async def get_level(
        cls,
        session: AsyncSession,
        member_id: int,
        app_id: int,
        *,
        primary_only: bool = True,
    ) -> int:
        """Essbase-уровень элемента (Level): 0 — лист, +1 на каждый уровень вниз.

        Уровень = глубина спуска от элемента до самого глубокого листа его
        поддерева (число рёбер): лист → 0, родитель листьев → 1.

        Считается по primary-пути (``primary_only=True``).
        """
        cte = cls._descendants_cte(member_id, app_id, primary_only=primary_only)
        stmt = select(func.max(cte.c.depth))
        max_depth = (await session.execute(stmt)).scalar()
        return int(max_depth or 0)

    @classmethod
    def _ancestors_cte(
        cls,
        member_id: int,
        app_id: int,
        *,
        parent_id: int | None = None,
        max_depth: int | None = None,
    ) -> CTE:
        """Рекурсивный CTE «путь вверх от узла» (обход по ``element_id``).

        Колонки: ``member_id`` (предок) и ``depth`` (1 — непосредственный родитель).

        Узел — вхождение ``(member_id, parent_id)``. Если ``parent_id`` задан,
        якорь берётся строго от этого ребра (разрешает shared-элемент); иначе — от
        **primary**-ребра («домашний» путь). Выше якоря поднимаемся по primary-
        рёбрам: инвариант «shared без детей» гарантирует, что у предка-родителя
        ровно один primary-родитель.
        """
        # Якорь — родитель узла.
        anchor = select(
            HierarchyOrm.parent_id.label("member_id"),
            literal(1, Integer).label("depth"),
        ).where(HierarchyOrm.element_id == member_id, HierarchyOrm.app_id == app_id)
        if parent_id is not None:
            anchor = anchor.where(HierarchyOrm.parent_id == parent_id)
        else:
            anchor = anchor.where(HierarchyOrm.is_primary.is_(True))

        cte = anchor.cte("ancestors", recursive=True)

        # Рекурсивный шаг — primary-родитель уже найденного предка.
        step = select(
            HierarchyOrm.parent_id,
            (cte.c.depth + 1).label("depth"),
        ).where(
            HierarchyOrm.element_id == cte.c.member_id,
            HierarchyOrm.app_id == app_id,
            HierarchyOrm.is_primary.is_(True),
        )
        if max_depth is not None:
            step = step.where(cte.c.depth < max_depth)

        return cte.union_all(step)

    @classmethod
    async def get_ancestors(
        cls,
        session: AsyncSession,
        member_id: int,
        app_id: int,
        *,
        parent_id: int | None = None,
        max_depth: int | None = None,
    ) -> list[tuple[int, int]]:
        """Предки узла ``(member_id, parent_id)``: ``[(member_id, depth), ...]``.

        Глубина 1 — непосредственный родитель. ``parent_id`` задаёт конкретное
        вхождение (узел) и разрешает shared-элемент; без него берётся primary-путь.
        """
        cte = cls._ancestors_cte(
            member_id, app_id, parent_id=parent_id, max_depth=max_depth
        )
        stmt = select(cte.c.member_id, cte.c.depth).order_by(
            cte.c.depth, cte.c.member_id
        )
        rows = (await session.execute(stmt)).all()
        return [(member_id, depth) for member_id, depth in rows]

    @classmethod
    async def get_depth(cls, session: AsyncSession, member_id: int, app_id: int) -> int:
        """Essbase-поколение (Generation) элемента по **primary-пути**: корень → 1.

        Поколение = число рёбер вверх до корня + 1. Поднимаемся только по
        primary-рёбрам, поэтому путь к корню единственный. Элемент без primary-
        родителя (только shared-родители) получает поколение 1.
        """
        cte = cls._ancestors_cte(member_id, app_id)
        stmt = select(func.max(cte.c.depth))
        max_depth = (await session.execute(stmt)).scalar()
        return int(max_depth or 0) + 1

    @classmethod
    async def get_base_elements(
        cls,
        session: AsyncSession,
        parent_id: int,
        app_id: int,
        *,
        primary_only: bool = False,
    ) -> list[int]:
        """id базовых элементов (листьев) в поддереве `parent_id`.

        Лист — потомок `parent_id`, у которого нет детей в приложении
        (ни разу не встречается как ``parent_id``). Возвращаются только id;
        элементы подгружает слой логики.
        """
        cte = cls._descendants_cte(parent_id, app_id, primary_only=primary_only)
        parents = select(HierarchyOrm.parent_id).where(HierarchyOrm.app_id == app_id)
        stmt = select(cte.c.member_id).where(cte.c.member_id.not_in(parents)).distinct()
        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def get_roots(cls, session: AsyncSession, app_id: int) -> list[int]:
        """id корней (элементов, у которых нет родителей, но есть дочерние).
        Возвращаем только id таких элементов, информацию по элементу подгружает слой логики"""
        children = select(HierarchyOrm.element_id).where(HierarchyOrm.app_id == app_id)
        stmt = (
            select(HierarchyOrm.parent_id)
            .where(
                HierarchyOrm.app_id == app_id, HierarchyOrm.parent_id.not_in(children)
            )
            .distinct()
            .order_by(HierarchyOrm.parent_id)
        )

        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def get_siblings(
        cls, session: AsyncSession, element_id: int, parent_id: int, app_id: int
    ) -> list[HierarchyOrm]:
        """Рёбра братьев — других детей узла `parent_id` в приложении.

        Сам ``element_id`` исключается; ``app_id`` обязателен, т.к. shared-элемент
        может быть родителем в нескольких приложениях. Итоговый порядок (по
        ``code``) задаёт слой логики.
        """
        stmt = (
            select(HierarchyOrm)
            .where(
                HierarchyOrm.parent_id == parent_id,
                HierarchyOrm.app_id == app_id,
                HierarchyOrm.element_id != element_id,
            )
            .order_by(HierarchyOrm.element_id)
        )
        return list((await session.execute(stmt)).scalars().all())

    @classmethod
    async def has_children(
        cls, session: AsyncSession, element_id: int, app_id: int
    ) -> bool:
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

    @classmethod
    async def count_descendants(
        cls,
        session: AsyncSession,
        parent_id: int,
        app_id: int,
        *,
        max_depth: int | None = None,
        primary_only: bool = False,
    ) -> int:
        """Размер поддерева `parent_id` — число **уникальных** потомков.

        Считается одним агрегатным запросом поверх ``_descendants_cte`` (строки
        не загружаются). ``DISTINCT member_id`` — как в ``get_base_elements``:
        shared-элемент, достижимый по нескольким рёбрам внутри поддерева,
        учитывается один раз (``get_descendants`` вернул бы его на каждое ребро).
        Сам `parent_id` в счёт не входит; ``max_depth``/``primary_only``
        ограничивают обход так же, как в ``get_descendants``.
        """
        cte = cls._descendants_cte(
            parent_id, app_id, max_depth=max_depth, primary_only=primary_only
        )
        stmt = select(func.count(distinct(cte.c.member_id))).select_from(cte)
        return int((await session.execute(stmt)).scalar() or 0)

    @classmethod
    async def get_subtree(
        cls,
        session: AsyncSession,
        parent_id: int,
        app_id: int,
        *,
        max_depth: int | None = None,
        primary_only: bool = False,
    ) -> list[tuple[int, int]]:
        """Рёбра поддерева `parent_id`: ``[(parent_id, element_id), ...]``.

        Возвращает **все рёбра** (parent → child) внутри поддерева, включая рёбра
        от самого `parent_id` к его детям; сам `parent_id` как потомок в результат
        не входит. Это «структурная» выборка: ``_descendants_cte`` вернула бы лишь
        плоский набор ``member_id`` без связи с родителем, по которому вложенное
        дерево не собрать. Обход ограничивают ``max_depth``/``primary_only``.
        """
        cte = cls._subtree_edges_cte(
            parent_id, app_id, max_depth=max_depth, primary_only=primary_only
        )
        stmt = select(cte.c.parent_id, cte.c.element_id)
        rows = (await session.execute(stmt)).all()
        return [(parent, element) for parent, element in rows]
