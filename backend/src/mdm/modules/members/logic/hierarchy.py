"""Бизнес-логика модуля members: рекурсивные обходы иерархии.

Репозиторий `HierarchyRepository` отдаёт «сырые» id и глубины (одна модель —
пишет без объединения с другими таблицами). Здесь объединяем их с данными
элементов через `MemberRepository` и собираем DTO. Именно слой логики
комбинирует данные из нескольких репозиториев.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from mdm.modules.members.repositories.hierarchy import HierarchyRepository
from mdm.modules.members.repositories.member import MemberRepository
from mdm.modules.members.repositories.membership import MembershipRepository
from mdm.modules.members.schemas.edge import Edge
from mdm.modules.members.schemas.hierarchy import (
    AddChild,
    GetChild,
    GetDescendant,
    GetMemberDepth,
    GetParent,
    GetSubtreeNode,
)
from mdm.modules.members.schemas.member import GetMember
from mdm.shared.common.errors import AlreadyExistsError, InvariantError, NotFoundError


class HierarchyService:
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

    @classmethod
    def _build_subtree_node(
        cls, member, children_map, by_id, ancestors
    ) -> GetSubtreeNode:
        """Рекурсивно собрать узел поддерева из ребра-карты (с защитой от циклов).

        ``children_map``: ``parent_id → [child_id, ...]``; ``by_id``: индекс
        элементов; ``ancestors`` — id на текущем пути (чтобы цикл в данных не
        привёл к бесконечной рекурсии).
        """
        node = GetSubtreeNode(**GetMember.model_validate(member).model_dump())
        if member.id in ancestors:
            return node
        next_ancestors = ancestors | {member.id}
        for child_id in children_map.get(member.id, ()):
            child = by_id.get(child_id)
            if child is None:
                continue
            node.children.append(
                cls._build_subtree_node(child, children_map, by_id, next_ancestors)
            )
        return node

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
        """Корни приложения — элементы, входящие в приложение (членство), но не
        являющиеся чьим-либо ребёнком. Порядок — по ``code`` (D-24).

        Основа — членство (``MembershipRepository``), а не «есть дети»: так корень
        виден и до появления первого ребёнка. Разность множеств считается здесь —
        репозитории остаются однмодельными.
        """
        member_ids = await MembershipRepository.get_application_member_ids(
            session, app_id
        )
        child_ids = set(await HierarchyRepository.get_child_ids(session, app_id))
        root_ids = [member_id for member_id in member_ids if member_id not in child_ids]
        members = await MemberRepository.get_by_ids(session, root_ids)
        by_id = {member.id: member for member in members}
        return sorted(
            (
                GetMember.model_validate(by_id[member_id])
                for member_id in root_ids
                if member_id in by_id
            ),
            key=lambda member: member.code,
        )

    @classmethod
    async def get_siblings(
        cls, session: AsyncSession, edge: Edge, app_id: int
    ) -> list[GetChild]:
        """Братья связи `edge` — другие дети того же родителя (порядок — по `code`).

        ``edge`` — ребро (родитель → элемент); возвращаются прочие дети того же
        родителя, без самого элемента.
        """
        edges = await HierarchyRepository.get_siblings(session, edge, app_id)
        members = await MemberRepository.get_by_ids(
            session, [sibling.element_id for sibling in edges]
        )
        by_id = {member.id: member for member in members}
        children = [
            cls._build_child(sibling, by_id[sibling.element_id])
            for sibling in edges
            if sibling.element_id in by_id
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
    async def count_descendants(
        cls,
        session: AsyncSession,
        parent_id: int,
        app_id: int,
        *,
        max_depth: int | None = None,
        primary_only: bool = False,
    ) -> int:
        """Размер поддерева `parent_id` — число уникальных потомков.

        Дешёвый счётчик (один агрегатный запрос, без загрузки элементов) — для
        мест, где нужен именно размер, а не сами потомки: индикатор «▸ N» в
        дереве (FR-10.2); «будет затронуто N элементов» в подтверждениях
        удаления/копирования/экспорта ветви; прогресс и оценка размера выгрузки
        на обходах (FR-5/FR-20); сверка размеров ветвей с лимитами целевых
        систем (FR-5.3, D-7); оценка зоны видимости по скоупу (FR-12.3).

        Вызывать по требованию, а не для каждого узла дерева.
        Семантику (уникальные потомки) и параметры см. в ``HierarchyRepository``.
        """
        return await HierarchyRepository.count_descendants(
            session,
            parent_id,
            app_id,
            max_depth=max_depth,
            primary_only=primary_only,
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
    ) -> GetSubtreeNode:
        """Дерево поддерева `parent_id`: корневой узел с вложенными детьми.

        Отдаётся сам `parent_id` как корень плюс все его потомки, вложенные в
        parent → child (порядок детей — по `code`, D-24). Нужно там, где важна
        структура, а не плоский список: экспорт/снапшот, отдача в форматы
        целевых систем, копирование/сравнение ветвей. Один round-trip: рёбра
        достаются одним рекурсивным CTE (см. репозиторий), элементы — одним
        запросом. Если элемента нет — ``NotFoundError``.
        """
        edges = await HierarchyRepository.get_subtree(
            session, parent_id, app_id, max_depth=max_depth, primary_only=primary_only
        )
        member_ids = {parent_id}
        children_map: dict[int, list[int]] = {}
        for parent, child in edges:
            member_ids.add(parent)
            member_ids.add(child)
            children_map.setdefault(parent, []).append(child)

        members = await MemberRepository.get_by_ids(session, list(member_ids))
        by_id = {member.id: member for member in members}
        root = by_id.get(parent_id)
        if root is None:
            raise NotFoundError(f"Member {parent_id} not found")

        # D-24: дети родителя — по `code`.
        for children in children_map.values():
            children.sort(
                key=lambda child_id: by_id[child_id].code if child_id in by_id else ""
            )

        return cls._build_subtree_node(root, children_map, by_id, frozenset())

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

    # --- Валидация целостности ---

    @classmethod
    async def validate_shared_is_leaf(
        cls, session: AsyncSession, app_id: int, parent_edge: Edge | None
    ) -> None:
        """Инвариант «shared — лист» (FR-2.4) для ``add_child``/``add_shared``.

        ``parent_edge`` — ребро **родителя** (``grandparent → parent``), под
        которое добавляем элемент. Проверяем, что это ребро **не shared**
        (``is_primary``): shared-вхождение — лист, вешать под него нельзя.

        ``parent_edge is None`` или ребра нет в БД (родитель — корень, без
        входящего ребра) — shared-признака нет, пропускаем.

        Нарушение → ``InvariantError`` (HTTP 409).
        """
        if parent_edge is None:
            return
        placement = await HierarchyRepository.get_edge(session, parent_edge, app_id)
        if placement is not None and not placement.is_primary:
            raise InvariantError(
                "Cannot nest under a shared edge: a shared occurrence must be a leaf"
            )

    @classmethod
    async def add_child(
        cls,
        session: AsyncSession,
        parent_edge: Edge | None,
        child: AddChild,
        *,
        do_commit: bool = True,
    ) -> GetChild:
        """Добавить связь ``parent → child`` и вернуть DTO добавленного ребёнка.

        ``parent_edge`` — вхождение **родителя** (``grandparent → parent``): по
        нему определяем, не является ли родитель shared-вхождением. ``None`` —
        родитель корневой (нет входящего ребра). Проверки до записи:

        - ``parent_edge.element_id`` (если задан) совпадает с ``child.parent_id``;
        - родитель существует (иначе FK-ошибка при вставке);
        - оба конца — члены приложения ``app_id`` (инвариант «ребро ⇒ членство»);
        - «shared — лист» (FR-2.4, ``validate_shared_is_leaf``): под shared-
          вхождение вешать нельзя — ни shared-, ни primary-ребёнка;
        - у элемента нет primary-родителя (FR-7), если ``child.is_primary``.

        ``do_commit``: ``True`` — закрыть транзакцию здесь (``commit``; при ошибке
        — ``rollback``); ``False`` — транзакцией управляет вызывающий (составные
        сценарии). Репозиторий делает только ``flush`` (см. ``dml.add_child``).
        """
        if parent_edge is not None and parent_edge.element_id != child.parent_id:
            raise InvariantError(
                f"Parent from edge ({parent_edge.element_id}) does not match "
                f"child.parent_id ({child.parent_id})"
            )

        # Родитель должен существовать: иначе FK-ошибка при вставке (HTTP 500).
        if await MemberRepository.get_by_id(session, child.parent_id) is None:
            raise NotFoundError(f"Parent member {child.parent_id} not found")

        # Инвариант «ребро ⇒ членство»: оба конца должны входить в приложение.
        if not await MembershipRepository.exists(
            session, child.app_id, child.parent_id
        ):
            raise InvariantError(
                f"Parent {child.parent_id} is not a member of application "
                f"{child.app_id}"
            )
        if not await MembershipRepository.exists(
            session, child.app_id, child.element_id
        ):
            raise InvariantError(
                f"Element {child.element_id} is not a member of application "
                f"{child.app_id}"
            )

        # Инвариант «shared — лист» (FR-2.4).
        await cls.validate_shared_is_leaf(session, child.app_id, parent_edge)

        # Один primary-родитель на (app, element): пре-проверка вместо ловли
        # IntegrityError частичного индекса ``uq_hierarchy_element_primary``.
        if child.is_primary and await HierarchyRepository.has_primary_parent(
            session, child.element_id, child.app_id
        ):
            raise AlreadyExistsError(
                f"Element {child.element_id} already has a primary parent "
                f"in application {child.app_id}"
            )

        try:
            edge = await HierarchyRepository.add_child(session, child)
            member = await MemberRepository.get_by_id(session, edge.element_id)
            if member is None:
                raise NotFoundError(f"Member {edge.element_id} not found")
            if do_commit:
                await session.commit()
        except Exception:
            # Откатываем только свою транзакцию: при ``do_commit=False`` её ведёт
            # вызывающий — рушить его незакоммиченную работу нельзя.
            if do_commit:
                await session.rollback()
            raise
        return cls._build_child(edge, member)
