"""Централизованный импорт ORM-моделей.

Регистрирует таблицы всех модулей в ``Base.metadata``. Нужен для Alembic
autogenerate и для разрешения строковых ссылок ``ForeignKey`` между модулями:
модели не импортируются сами по себе, поэтому без этого вызова метаданные пусты.

Обход — по каталогам ``mdm/modules/*/models``: новый модуль подхватывается
автоматически, список поддерживать не нужно.
"""

import importlib
import pkgutil

import mdm.modules


def import_all_models() -> None:
    """Импортирует все пакеты ``models`` во всех модулях (регистрация в metadata)."""

    prefix = f"{mdm.modules.__name__}."
    for module_info in pkgutil.iter_modules(mdm.modules.__path__, prefix=prefix):
        if not module_info.ispkg:
            continue

        models_pkg_name = f"{module_info.name}.models"
        try:
            models_pkg = importlib.import_module(models_pkg_name)
        except ModuleNotFoundError as exc:
            if exc.name != models_pkg_name:
                raise
            continue

        for _, model_name, _ in pkgutil.iter_modules(
            models_pkg.__path__, prefix=f"{models_pkg_name}."
        ):
            importlib.import_module(model_name)
