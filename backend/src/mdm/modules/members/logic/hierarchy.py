"""Бизнес-логика модуля members: рекурсивные обходы иерархии.

Репозиторий `HierarchyRepository` отдаёт «сырые» id и глубины (одна модель —
пишет без объединения с другими таблицами). Здесь объединяем их с данными
элементов через `MemberRepository` и собираем DTO. Именно слой логики
комбинирует данные из нескольких репозиториев.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.repositories.hierarchy import HierarchyRepository
from mdm.modules.members.repositories.member import MemberRepository
from mdm.modules.members.schemas.hierarchy import (
    GetChild,
    GetDescendant,
    GetMemberDepth,
    GetParent,
)
from mdm.modules.members.schemas.member import GetMember


class HierarchyService:
    @classmethod
    async def _with_depth(
        cls, session: AsyncSession, pairs: list[tuple[int, int]]
    ) -> list[GetMemberDepth]:
        """Собрать ``[(member, depth)]``: подгрузить элементы и склеить с глубиной."""
        members = await MemberRepository.get_by_ids(
            session, [member_id for member_id, _ in pairs]
        )
        by_id = {member.id: member for member in members}
        items = [
            GetMemberDepth(
                depth=depth, **GetMember.model_validate(by_id[member_id]).model_dump()
            )
            for member_id, depth in pairs
            if member_id in by_id
        ]
        # D-24: порядок — по глубине, внутри уровня — по `code`.
        items.sort(key=lambda item: (item.depth, item.code))
        return items

    @classmethod
    async def get_descendants(
        cls,
        session: AsyncSession,
        parent_id: int,
        app_id: int,
        *,
        max_depth: int | None = None,
        primary_only: bool = False,
    ) -> list[GetDescendant]:
        """Потомки узла `parent_id` (глубина + признак primary, порядок по `code`)."""
        rows = await HierarchyRepository.get_descendants(
            session, parent_id, app_id, max_depth=max_depth, primary_only=primary_only
        )
        members = await MemberRepository.get_by_ids(session, [row[0] for row in rows])
        by_id = {member.id: member for member in members}
        items = [
            GetDescendant(
                depth=depth,
                is_primary=is_primary,
                **GetMember.model_validate(by_id[member_id]).model_dump(),
            )
            for member_id, depth, is_primary in rows
            if member_id in by_id
        ]
        items.sort(key=lambda item: (item.depth, item.code))
        return items

    @classmethod
    async def get_ancestors(
        cls,
        session: AsyncSession,
        member_id: int,
        app_id: int,
        *,
        parent_id: int | None = None,
        max_depth: int | None = None,
    ) -> list[GetMemberDepth]:
        """Предки узла ``(member_id, parent_id)``, с глубиной.

        ``parent_id`` — конкретное вхождение (узел); без него — primary-путь.
        """
        pairs = await HierarchyRepository.get_ancestors(
            session, member_id, app_id, parent_id=parent_id, max_depth=max_depth
        )
        return await cls._with_depth(session, pairs)

    @classmethod
    async def get_roots(cls, session: AsyncSession, app_id: int) -> list[GetMember]:
        """Элементы-корни в приложении"""
        ids = await HierarchyRepository.get_roots(session, app_id)
        members = await MemberRepository.get_by_ids(session, ids)
        by_id = {member.id: member for member in members}
        return sorted(
            (
                GetMember.model_validate(by_id[member_id])
                for member_id in ids
                if member_id in by_id
            ),
            key=lambda member: member.code,
        )

    @classmethod
    async def get_siblings(
        cls, session: AsyncSession, element_id: int, parent_id: int, app_id: int
    ) -> list[GetChild]:
        """Братья элемента — другие дети того же родителя (порядок — по `code`)."""
        edges = await HierarchyRepository.get_siblings(
            session, element_id, parent_id, app_id
        )
        members = await MemberRepository.get_by_ids(
            session, [edge.element_id for edge in edges]
        )
        by_id = {member.id: member for member in members}
        children = [
            cls._build_child(edge, by_id[edge.element_id])
            for edge in edges
            if edge.element_id in by_id
        ]
        children.sort(key=lambda child: child.code)
        return children

    @classmethod
    async def has_children(
        cls, session: AsyncSession, element_id: int, app_id: int
    ) -> bool:
        """Есть ли у элемента дети в приложении (индикатор раскрытия дерева)."""
        return await HierarchyRepository.has_children(session, element_id, app_id)

    @classmethod
    async def get_level(
        cls,
        session: AsyncSession,
        member_id: int,
        app_id: int,
        *,
        primary_only: bool = True,
    ) -> int:
        """Essbase-уровень элемента: 0 — лист (по primary-пути; см. репозиторий)."""
        return await HierarchyRepository.get_level(
            session, member_id, app_id, primary_only=primary_only
        )

    @classmethod
    async def get_depth(cls, session: AsyncSession, member_id: int, app_id: int) -> int:
        """Essbase-поколение элемента: корень → 1 (по primary-пути; см. репозиторий)."""
        return await HierarchyRepository.get_depth(session, member_id, app_id)

    @classmethod
    async def get_base_elements(
        cls,
        session: AsyncSession,
        parent_id: int,
        app_id: int,
        *,
        primary_only: bool = False,
    ) -> list[GetMember]:
        """Базовые элементы (листья) в поддереве `parent_id` (по коду)."""
        ids = await HierarchyRepository.get_base_elements(
            session, parent_id, app_id, primary_only=primary_only
        )
        members = await MemberRepository.get_by_ids(session, ids)
        by_id = {member.id: member for member in members}
        return sorted(
            (
                GetMember.model_validate(by_id[member_id])
                for member_id in ids
                if member_id in by_id
            ),
            key=lambda member: member.code,
        )

    @classmethod
    async def get_parents(
        cls, session: AsyncSession, element_id: int, app_id: int
    ) -> list[GetParent]:
        """Родители `element_id` (where-used, порядок — по `code`).

        Для каждого родителя ``is_primary`` показывает, привязан ли запрашиваемый
        элемент к нему как primary -- или это shared-вхождение.
        """
        edges = await HierarchyRepository.get_parents(session, element_id, app_id)
        members = await MemberRepository.get_by_ids(
            session, [edge.parent_id for edge in edges]
        )
        by_id = {member.id: member for member in members}
        parents = [
            cls._build_parent(edge, by_id[edge.parent_id])
            for edge in edges
            if edge.parent_id in by_id
        ]
        parents.sort(key=lambda parent: parent.code)
        return parents

    @classmethod
    async def get_children(
        cls, session: AsyncSession, parent_id: int, app_id: int
    ) -> list[GetChild]:
        """Прямые дети узла `parent_id` (порядок — по `code`, D-24)."""
        edges = await HierarchyRepository.get_children(session, parent_id, app_id)
        members = await MemberRepository.get_by_ids(
            session, [edge.element_id for edge in edges]
        )
        by_id = {member.id: member for member in members}
        children = [
            cls._build_child(edge, by_id[edge.element_id])
            for edge in edges
            if edge.element_id in by_id
        ]
        children.sort(key=lambda child: child.code)
        return children

    @classmethod
    async def get_children_bulk(
        cls, session: AsyncSession, parent_ids: list[int], app_id: int
    ) -> dict[int, list[GetChild]]:
        """Дети для пачки родителей: ``{parent_id: [child, ...]}`` (по `code`)."""
        edges = await HierarchyRepository.get_children_bulk(session, parent_ids, app_id)
        members = await MemberRepository.get_by_ids(
            session, [edge.element_id for edge in edges]
        )
        by_id = {member.id: member for member in members}
        grouped: dict[int, list[GetChild]] = {parent_id: [] for parent_id in parent_ids}
        for edge in edges:
            member = by_id.get(edge.element_id)
            if member is None:
                continue
            grouped[edge.parent_id].append(cls._build_child(edge, member))
        for children in grouped.values():
            children.sort(key=lambda child: child.code)
        return grouped

    @staticmethod
    def _build_child(edge, member) -> GetChild:
        """Собрать DTO ребёнка из строки связи и элемента (объединение моделей)."""
        return GetChild(
            agg_weight=edge.agg_weight,
            is_primary=edge.is_primary,
            **GetMember.model_validate(member).model_dump(),
        )

    @staticmethod
    def _build_parent(edge, member) -> GetParent:
        """Собрать DTO родителя из строки связи и элемента (объединение моделей)."""
        return GetParent(
            agg_weight=edge.agg_weight,
            is_primary=edge.is_primary,
            **GetMember.model_validate(member).model_dump(),
        )
