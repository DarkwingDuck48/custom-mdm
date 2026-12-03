"""Определение таблицы Member - базовое определение элемента в приложении"""

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from mdm.platform.audit import AuditMixin
from mdm.platform.db import Base


class MemberOrm(AuditMixin, Base):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
