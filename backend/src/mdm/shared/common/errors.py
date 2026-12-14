"""Доменные ошибки, общие для модулей.

Слой `logic` бросает эти ошибки, не зная про HTTP; перевод в HTTP-статусы
выполняется обработчиками в `mdm.main` (404/409).
"""


class DomainError(Exception):
    """Базовая ошибка домена."""


class NotFoundError(DomainError):
    """Запрошенная сущность не найдена."""


class AlreadyExistsError(DomainError):
    """Нарушение уникальности: сущность с такими ключами уже существует."""


class InvariantError(DomainError):
    """Нарушение доменного инварианта (например, «shared-вхождение — лист»)."""
