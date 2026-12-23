from pydantic import BaseModel, ConfigDict


class Membership(BaseModel):
    """Единая модель для работы с членством в приложении"""

    app_id: int
    element_id: int

    model_config = ConfigDict(from_attributes=True)


class AddMembership(BaseModel):
    """Тело запроса: включить элемент в приложение (``element_id`` — в пути)."""

    app_id: int
