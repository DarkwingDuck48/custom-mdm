"""DTO-схемы модуля members: строки иерархии."""

from pydantic import BaseModel, ConfigDict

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
