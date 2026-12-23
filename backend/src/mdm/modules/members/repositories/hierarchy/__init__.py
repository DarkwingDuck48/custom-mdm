"""Публичный фасад репозитория Hierarchy.

Подход: декомпозиция репозитория «модульные функции + фасад»
------------------------------------------------------------
Крупный репозиторий режется по **назначению** на модули-реализации, а класс
``HierarchyRepository`` остаётся публичным фасадом:

- ``reads`` — прямые выборки по рёбрам иерархии;
- ``traversal`` — рекурсивные обходы (``WITH RECURSIVE``);
- ``dml`` — запись (``INSERT``), только ``flush`` (коммит — снаружи).

Публичный API пакета объявлен через ``__all__`` — из пакета предназначен к
импорту только ``HierarchyRepository``.

Фасад состоит из **явных ``async``-обёрток**: каждая делегирует в модуль-
реализацию, сохраняя прежнюю сигнатуру и публичный контракт. Почему обёртки,
а не ``staticmethod(reads.get_by_id)``:

- из класса сразу видно, что метод асинхронный (``async def``), а не спрятан за
  алиасом;
- переход к определению и автодополнение IDE ведут в фасад;
- тип возврата указан явно и не зависит от вывода анализатора типов.

Одна модель — ``HierarchyOrm``; SQLAlchemy остаётся в слое ``repositories``.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.models.hierarchy import HierarchyOrm
from mdm.modules.members.repositories.hierarchy import dml, reads, traversal
from mdm.modules.members.schemas.edge import Edge
from mdm.modules.members.schemas.hierarchy import AddChild

__all__ = ["HierarchyRepository"]


class HierarchyRepository:
    # --- Прямые выборки по рёбрам (reads) ---

    @classmethod
    async def get_by_id(
        cls, session: AsyncSession, hierarchy_id: int
    ) -> HierarchyOrm | None:
        """Строка иерархии по id (чистый ORM-объект)."""
        return await reads.get_by_id(session, hierarchy_id)

    @classmethod
    async def get_by_id_detailed(
        cls, session: AsyncSession, hierarchy_id: int
    ) -> HierarchyOrm | None:
        """Строка иерархии по id с подгруженными ``element``/``parent``."""
        return await reads.get_by_id_detailed(session, hierarchy_id)

    @classmethod
    async def get_edge(
        cls, session: AsyncSession, edge: Edge, app_id: int
    ) -> HierarchyOrm | None:
        """Ребро по паре концов (``edge``) в приложении (не более одной строки)."""
        return await reads.get_edge(session, edge, app_id)

    @classmethod
    async def get_children(
        cls, session: AsyncSession, parent_id: int, app_id: int
    ) -> list[HierarchyOrm]:
        """Прямые дети узла ``parent_id`` в приложении (рёбра parent→child)."""
        return await reads.get_children(session, parent_id, app_id)

    @classmethod
    async def get_children_bulk(
        cls, session: AsyncSession, parent_ids: list[int], app_id: int
    ) -> list[HierarchyOrm]:
        """Дети для пачки родителей одним запросом (анти-N+1)."""
        return await reads.get_children_bulk(session, parent_ids, app_id)

    @classmethod
    async def get_parents(
        cls, session: AsyncSession, element_id: int, app_id: int
    ) -> list[HierarchyOrm]:
        """Родители элемента в приложении (рёбра)."""
        return await reads.get_parents(session, element_id, app_id)

    @classmethod
    async def get_child_ids(cls, session: AsyncSession, app_id: int) -> list[int]:
        """id всех элементов-детей приложения (``element_id`` рёбер приложения)."""
        return await reads.get_child_ids(session, app_id)

    @classmethod
    async def get_siblings(
        cls, session: AsyncSession, edge: Edge, app_id: int
    ) -> list[HierarchyOrm]:
        """Рёбра братьев — других детей узла ``edge.parent_id`` (без элемента)."""
        return await reads.get_siblings(session, edge, app_id)

    @classmethod
    async def has_children(
        cls, session: AsyncSession, element_id: int, app_id: int
    ) -> bool:
        """Есть ли у узла дети в приложении."""
        return await reads.has_children(session, element_id, app_id)

    @classmethod
    async def has_primary_parent(
        cls, session: AsyncSession, element_id: int, app_id: int
    ) -> bool:
        """Есть ли у элемента primary-родитель в приложении."""
        return await reads.has_primary_parent(session, element_id, app_id)

    # --- Рекурсивные обходы (traversal) ---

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
        """Потомки узла: ``[(member_id, depth, is_primary), ...]`` (глубина 1 — дети)."""
        return await traversal.get_descendants(
            session, parent_id, app_id, max_depth=max_depth, primary_only=primary_only
        )

    @classmethod
    async def get_level(
        cls,
        session: AsyncSession,
        member_id: int,
        app_id: int,
        *,
        primary_only: bool = True,
    ) -> int:
        """Essbase-уровень элемента: 0 — лист, +1 за уровень вниз (по primary-пути)."""
        return await traversal.get_level(
            session, member_id, app_id, primary_only=primary_only
        )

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
        """Предки узла: ``[(member_id, depth), ...]`` (глубина 1 — родитель)."""
        return await traversal.get_ancestors(
            session, member_id, app_id, parent_id=parent_id, max_depth=max_depth
        )

    @classmethod
    async def get_depth(cls, session: AsyncSession, member_id: int, app_id: int) -> int:
        """Essbase-поколение элемента: корень → 1 (по primary-пути)."""
        return await traversal.get_depth(session, member_id, app_id)

    @classmethod
    async def get_base_elements(
        cls,
        session: AsyncSession,
        parent_id: int,
        app_id: int,
        *,
        primary_only: bool = False,
    ) -> list[int]:
        """id базовых элементов (листьев) в поддереве ``parent_id``."""
        return await traversal.get_base_elements(
            session, parent_id, app_id, primary_only=primary_only
        )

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
        """Число уникальных потомков ``parent_id`` (один агрегатный запрос)."""
        return await traversal.count_descendants(
            session, parent_id, app_id, max_depth=max_depth, primary_only=primary_only
        )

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
        """Рёбра поддерева: ``[(parent_id, element_id), ...]``."""
        return await traversal.get_subtree(
            session, parent_id, app_id, max_depth=max_depth, primary_only=primary_only
        )

    # --- DML операции (write\delete\update) ---
    @classmethod
    async def add_child(cls, session: AsyncSession, child: AddChild) -> HierarchyOrm:
        """Создать связь ``parent → child`` (INSERT + ``flush``, без коммита)."""
        return await dml.add_child(session, child)
