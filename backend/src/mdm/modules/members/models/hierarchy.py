"""Определение таблицы Hierarchy - строка иерархии (связь parent → child)."""

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mdm.modules.members.models.member import MemberOrm
from mdm.platform import Base
from mdm.platform.audit import AuditMixin


class HierarchyOrm(AuditMixin, Base):
    __tablename__ = "hierarchy"

    __table_args__ = (
        # Ребро parent→element не дублируется в рамках приложения.
        UniqueConstraint("app_id", "element_id", "parent_id"),
        # Не более ОДНОГО primary-родителя у элемента В РАМКАХ приложения;
        # не-primary родителей — сколько угодно. Частичный уникальный индекс.
        Index(
            "uq_hierarchy_element_primary",
            "app_id",
            "element_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
        # Спуск по дереву в рамках приложения: фильтр (app_id, parent_id).
        Index("ix_hierarchy_app_parent", "app_id", "parent_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    element_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"), index=True, nullable=False
    )
    parent_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"), index=True, nullable=False
    )
    app_id: Mapped[int] = mapped_column(Integer, nullable=False)
    agg_weight: Mapped[float] = mapped_column(
        Float, default=1.0, server_default=text("1.0")
    )
    is_primary: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )

    # foreign_keys обязателен: обе связи ведут в `members`.
    element: Mapped[MemberOrm] = relationship(foreign_keys=[element_id])
    parent: Mapped[MemberOrm] = relationship(foreign_keys=[parent_id])
