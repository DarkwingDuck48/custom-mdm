"""Примеси общих колонок моделей: метки времени и аудит (кто/когда).

Это сквозной DB-механизм `platform` (см. `docs/architecture/02-workspace.md`).
Дополняет централизованный журнал `AuditEntry` (FR-13, модуль `versions`):
здесь — «последний автор/время» прямо в строке сущности.

Замечание: `created_by`/`updated_by` пока **nullable** — принципал появится
вместе с аутентификацией (D-13). После её внедрения `created_by` можно сделать
обязательным.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column


class TimestampMixin:
    """Даты создания и последнего изменения записи."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class AuditMixin(TimestampMixin):
    """Метки времени плюс автор создания и автор последнего изменения (FK на `users`)."""

    created_by: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id"), nullable=True
    )
    updated_by: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id"), nullable=True
    )
