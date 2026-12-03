from sqlalchemy import Boolean, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from mdm.platform import Base


class HierarchyOrm(Base):
    __tablename__ = "hierarchy"

    __table_args__ = (
        UniqueConstraint("element_id", "parent_id"),
        UniqueConstraint("element_id", "is_primary"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    element_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    parent_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    app_id: Mapped[int] = mapped_column(Integer, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
