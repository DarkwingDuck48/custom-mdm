"""Схема ребра иерархии ``Edge`` — параметр функций модуля members.

``Edge`` — это **только пара концов связи**: ``parent_id`` и ``element_id``.
Нужен, чтобы унифицировать параметры функций, работающих со связью
(``add_child``/``add_shared``/``remove_relationship``/``validate_shared_is_leaf``
и т.п.): вместо двух отдельных id передаём один объект — сразу видно, что это
ребро «родитель → элемент».

Свойства связи (``is_primary``, ``agg_weight``) сюда **не** входят — это не
полная форма строки ``HierarchyOrm``; при необходимости их берут из БД по месту.

Соответствует сущности ``Relationship`` доменной модели (глоссарий:
«Связь (Relationship / Parent-Child)»).
"""

from pydantic import BaseModel, ConfigDict


class Edge(BaseModel):
    """Ребро иерархии: пара ``parent_id`` → ``element_id`` (без свойств связи)."""

    model_config = ConfigDict(frozen=True)

    parent_id: int
    element_id: int
