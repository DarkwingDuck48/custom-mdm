# Развёртывание (deploy)

Docker Compose-стек Custom MDM: **postgres**, **redis**, **backend**, **frontend**.
Состав контейнеров и обоснование — `../docs/architecture/04-deployment-and-plugins.md`.

## Быстрый запуск

```bash
cd deploy
cp .env.example .env         # при необходимости измените POSTGRES_PASSWORD
docker compose up --build
```

После старта:

| Сервис      | Адрес                                  |
| ----------- | -------------------------------------- |
| Frontend    | http://localhost:8080                  |
| Backend API | http://localhost:8000/api              |
| API (docs)  | http://localhost:8000/docs             |
| Health      | http://localhost:8000/api/health       |
| Readiness   | http://localhost:8000/api/health/ready |

## Остановка

```bash
docker compose down          # остановить
docker compose down -v       # остановить и удалить тома (БД, Redis)
```

## Проверки (линт и тесты)

Локальная проверка backend без Docker (требуется `uv`):

```bash
bash deploy/check.sh
```

Скрипт прогоняет: `ruff check` (линт), `import-linter` (границы слоёв/модулей)
и `pytest` (тесты). Возвращает ненулевой код, если хотя бы одна проверка упала.

## Заметки

- Backend запускается в **dev-режиме** (`--reload`) с монтированием `../backend/src`.
- Frontend собирается как статика (Vite) и раздаётся nginx; `/api/` проксируется на `backend`.
- **Миграции БД применяются автоматически** при старте `backend` (entrypoint → `alembic upgrade head`). Отключить — `MDM_RUN_MIGRATIONS=false`; вручную — `docker compose exec backend alembic upgrade head`.
- Прямые интеграции Oracle (`integration-*`) — после MVP, см. docs.
- Worker (фоновые задачи) в этот срез не входит — добавится отдельным сервисом.
