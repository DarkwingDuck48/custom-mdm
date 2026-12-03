"""Модель Project - объект для объединения приложений в единый workspace"""

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from mdm.platform.audit import AuditMixin
from mdm.platform.db import Base


class ProjectsOrm(AuditMixin, Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
