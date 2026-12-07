"""DTO-схемы модуля members: строки иерархии."""

from pydantic import BaseModel, ConfigDict, Field

from mdm.modules.members.schemas.member import GetMember


class GetHierarchyBase(BaseModel):
    """Плоское представление строки иерархии (id-ссылки и флаги)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    element_id: int
    parent_id: int
    app_id: int
    is_primary: bool


class GetHierarchyDetailed(BaseModel):
    """Строка иерархии с развёрнутыми элементами (``element``/``parent``).

    Источник атрибутов — ORM-связи ``HierarchyOrm.element``/``.parent``
    (их нужно подгружать заранее, см. ``HierarchyRepository``).
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    element: GetMember
    parent: GetMember
    app_id: int
    is_primary: bool


class GetMemberDepth(GetMember):
    """Элемент с глубиной обхода: 1 — прямой сосед (ребёнок/родитель)."""

    depth: int


class GetDescendant(GetMemberDepth):
    """Потомок: элемент + глубина + признак primary-ребра (под родителем)."""

    is_primary: bool


class GetChild(GetMember):
    """Элемент-потомок с атрибутами связи (вес агрегации, признак primary)."""

    agg_weight: float
    is_primary: bool


class GetSubtreeNode(GetMember):
    """Узел поддерева: элемент с **вложенными** детьми (nested-дерево).

    Рекурсивная схема: ``children`` — прямые дети узла (каждый — такой же узел).
    Порядок детей — по ``code`` (D-24). Лист — узел с пустым ``children``.
    """

    children: list["GetSubtreeNode"] = Field(default_factory=list)


class GetParent(GetMember):
    """Элемент-родитель в where-used (``get_parents``).

    ``is_primary`` описывает вхождение **дочернего элемента** (того, по которому
    строится запрос) под этим родителем: ``True`` — родитель primary;
    ``False`` — shared-вхождение (у элемента есть более одного родителя).
    ``agg_weight`` — вес агрегации этого дочернего элемента под родителем.
    """

    agg_weight: float
    is_primary: bool
