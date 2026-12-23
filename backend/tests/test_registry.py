"""Все ORM-модели модулей должны импортироваться без ошибок.

Регрессия-тест: ``import_all_models()`` вызывается в ``alembic/env.py`` для
autogenerate. Если модель не маппится (например, нет первичного ключа) — падают
миграции. Здесь это ловится без БД.
"""

from mdm.registry import import_all_models


def test_all_models_import() -> None:
    import_all_models()
