"""DTO-схемы модуля members: чтение и запись элементов."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GetMemberAttr(BaseModel):
    id: int
    name: str
    value: Any


class GetMember(BaseModel):
    """Элемент для чтения (отдаётся API).

    ``from_attributes=True`` позволяет собирать схему прямо из ORM-объекта.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    description: str


class GetMemberWithAttrs(GetMember):
    attrs: list[GetMemberAttr]


class CreateMember(BaseModel):
    """Данные для создания элемента."""

    code: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=200)


class UpdateMember(BaseModel):
    """Данные для обновления элемента (передаются только изменяемые поля)."""

    code: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, min_length=1, max_length=200)
