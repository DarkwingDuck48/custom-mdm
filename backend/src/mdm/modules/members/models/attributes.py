"""Определения атрибутов элементов и их значений.

`MemberAttributesOrm` — описание атрибута (метамодель),
`MemberAttributesValuesOrm` — значение атрибута у конкретного `Member` (EAV).
"""

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from mdm.platform.audit import AuditMixin
from mdm.platform.db import Base


class MemberAttributesOrm(AuditMixin, Base):
    __tablename__ = "memberattributes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(String(400), nullable=True)
    preset_name: Mapped[str] = mapped_column(String(80), nullable=True)
    data_type: Mapped[str] = mapped_column(String(80), nullable=False)


class MemberAttributesValuesOrm(AuditMixin, Base):
    __tablename__ = "memberattributesvalues"

    # У одного элемента не может быть больше одного значения на атрибут.
    __table_args__ = (UniqueConstraint("member_id", "attribute_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("members.id"), index=True, nullable=False
    )
    attribute_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("memberattributes.id"), index=True, nullable=False
    )
    value: Mapped[str] = mapped_column(Text, nullable=True)
