"""Проверка сборки nested-дерева ``get_subtree`` (без обращения к БД)."""

from types import SimpleNamespace

from mdm.modules.members.logic.hierarchy import HierarchyService


def _member(member_id: int, code: str) -> SimpleNamespace:
    return SimpleNamespace(id=member_id, code=code, description=code.lower())


def test_build_subtree_node_nests_children() -> None:
    by_id = {1: _member(1, "A"), 2: _member(2, "B"), 3: _member(3, "C")}
    children_map = {1: [2, 3]}

    root = HierarchyService._build_subtree_node(
        by_id[1], children_map, by_id, frozenset()
    )

    assert root.id == 1
    assert [child.id for child in root.children] == [2, 3]
    assert root.children[0].children == []


def test_build_subtree_node_stops_on_cycle() -> None:
    by_id = {1: _member(1, "A"), 2: _member(2, "B")}
    children_map = {1: [2], 2: [1]}  # цикл A → B → A

    root = HierarchyService._build_subtree_node(
        by_id[1], children_map, by_id, frozenset()
    )

    # B раскрыт, повторный A — лист (защита от зацикливания).
    assert root.children[0].id == 2
    assert root.children[0].children[0].id == 1
    assert root.children[0].children[0].children == []
