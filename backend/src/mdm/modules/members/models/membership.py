"""Модель для хранения членства элемента в приложении"""

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from mdm.platform.db import Base


class MembershipOrm(Base):
    __tablename__ = "membership"

    app_id: Mapped[int] = mapped_column(Integer, nullable=False)
    element_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
