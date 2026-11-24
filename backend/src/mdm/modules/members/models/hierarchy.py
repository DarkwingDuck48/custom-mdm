from sqlalchemy import Integer
from sqlalchemy.orm import Mapped, mapped_column

from mdm.platform import Base


class HierarchyOrm(Base):
    __tablename__ = "hierarchy"
    element_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    parent_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    app_id: Mapped[int] = mapped_column(Integer, nullable=False)
