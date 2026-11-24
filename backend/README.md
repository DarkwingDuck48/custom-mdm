# Backend (MDM)

Backend MDM-системы для Oracle Hyperion / EPM: **Python + FastAPI**,
модульный монолит (модули по bounded contexts + worker).

Проектирование и структура — в `../docs/` (см. `docs/architecture/02-workspace.md`).

## Разработка

```bash
uv sync
uv run uvicorn mdm.main:app --reload      # http://localhost:8000
uv run pytest
uv run ruff check .
```

## Миграции (Alembic, async PostgreSQL)

Конфигурация — `alembic.ini` + `alembic/` (async-шаблон). URL БД в `env.py`
берётся из настроек приложения (`MDM_DATABASE_URL`; по умолчанию — локальный
Postgres `postgresql+asyncpg://mdm:mdm@localhost:5432/mdm`).

```bash
uv run alembic revision --autogenerate -m "описание"   # создать миграцию
uv run alembic upgrade head                            # применить
uv run alembic downgrade -1                            # откатить на шаг
uv run alembic current                                 # текущая ревизия
```

В контейнере миграции применяются **автоматически** при старте `backend`
(entrypoint → `alembic upgrade head`; отключается `MDM_RUN_MIGRATIONS=false`).
Вручную:

```bash
docker compose -f ../deploy/docker-compose.yml exec backend alembic upgrade head
```
