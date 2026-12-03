"""Определение таблицы Hierarchy - строка иерархии (связь parent → child)."""

from sqlalchemy import Boolean, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mdm.modules.members.models.member import MemberOrm
from mdm.platform import Base
from mdm.platform.audit import AuditMixin


class HierarchyOrm(AuditMixin, Base):
    __tablename__ = "hierarchy"

    __table_args__ = (
        UniqueConstraint("element_id", "parent_id"),
        UniqueConstraint("element_id", "is_primary"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    element_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"), index=True, nullable=False
    )
    parent_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"), index=True, nullable=False
    )
    app_id: Mapped[int] = mapped_column(Integer, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)

    # foreign_keys обязателен: обе связи ведут в `members`.
    element: Mapped[MemberOrm] = relationship(foreign_keys=[element_id])
    parent: Mapped[MemberOrm] = relationship(foreign_keys=[parent_id])
