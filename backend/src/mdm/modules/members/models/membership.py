"""Модель членства элемента в приложении (element ↔ application)."""

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from mdm.platform.audit import AuditMixin
from mdm.platform.db import Base


class MembershipOrm(AuditMixin, Base):
    """Членство элемента в приложении.

    Составной первичный ключ ``(app_id, element_id)``: элемент входит в приложение
    не более одного раза (он же обеспечивает уникальность пары).
    """

    __tablename__ = "membership"

    app_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    element_id: Mapped[int] = mapped_column(ForeignKey("members.id"), primary_key=True)
