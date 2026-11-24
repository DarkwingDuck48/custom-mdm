# Custom MDM

Кастомная **MDM-система** (Master Data Management) для ведения справочников на
проектах внедрения и модернизации **Oracle Hyperion / Oracle EPM** (HFM, Planning,
Essbase). Замещает и дополняет Oracle DRM: приём НСИ → гармонизация → управление →
распределение в целевые системы.

Полное проектирование — в [`docs/`](docs/README.md).

## Стек

- **Backend**: Python 3.12+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0 (async) + asyncpg.
- **Frontend**: ReactJS + JavaScript (Vite), Ant Design, TanStack Query, axios.
- **Данные**: PostgreSQL (операционный стор), Redis (кэш/очередь).
- **Развёртывание**: Docker Compose.

## Структура

```
custom-mdm/
├── backend/     # Python/FastAPI (модульный монолит + worker)
├── frontend/    # React (JS, Vite) SPA
├── deploy/      # docker-compose и сопутствующее
└── docs/        # требования, архитектура, roadmap
```

## Быстрый запуск (Docker)

```bash
cd deploy
cp .env.example .env
docker compose up --build
```

- Frontend: <http://localhost:8080>
- Backend API: <http://localhost:8000/api>
- OpenAPI (Swagger): <http://localhost:8000/docs>
- Health: <http://localhost:8000/api/health>, readiness: <http://localhost:8000/api/health/ready>

Подробнее — [`deploy/README.md`](deploy/README.md).

## Локальная разработка

Backend:

```bash
cd backend
uv sync
uv run uvicorn mdm.main:app --reload      # http://localhost:8000
uv run pytest                             # тесты
```

Frontend:

```bash
cd frontend
npm install
npm run dev                               # http://localhost:5173 (проксирует /api на :8000)
```
