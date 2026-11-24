# 01. Технологический стек

Статус: стек **пересмотрен** (D-19): backend — **Python (FastAPI)**, frontend —
**ReactJS**. Решения D-1…D-18 сохранены.

## 1. Сводка решений

| Область            | Решение                              | Статус       |
| ------------------ | ------------------------------------ | ------------ |
| Язык (backend)     | **Python 3.12+**                     | ✅ D-19      |
| Тип приложения     | Серверное веб-приложение             | ✅ D-1       |
| Развёртывание      | **Полностью в контейнерах**          | ✅ D-10      |
| Асинхронность      | ASGI + `asyncio`                     | рекомендация |
| HTTP-фреймворк     | **FastAPI** (+ Uvicorn)              | ✅ D-19      |
| Валидация/DTO      | **Pydantic v2**                      | рекомендация |
| Операционный стор  | **PostgreSQL** (свой контейнер)      | ✅ D-10      |
| Доступ к данным    | **SQLAlchemy 2.0** (async) + Alembic | рекомендация |
| Кэш/очередь/сессии | **Redis** (свой контейнер)           | ✅ D-10      |
| Клиент             | **ReactJS (JavaScript)** + Vite      | ✅ D-19/D-22 |
| Интеграции         | Python extras + entry-point плагины  | ✅ D-11      |
| Логирование        | `structlog`                          | рекомендация |
| Тесты              | `pytest` + `hypothesis`              | рекомендация |

## 2. Язык и рантайм

- **Python 3.12+**, асинхронный рантайм (`asyncio`).
- **Строгая типизация** через `type hints` + **mypy/pyright** (строгий режим) —
  это замена «сильной типизации» Rust.
- Управление зависимостями: **`uv`** (рекоменд.) или Poetry; `pyproject.toml`.

## 3. Backend

- **FastAPI** (ASGI) — роутинг, DI, валидация.
- **Uvicorn** (dev) / **Gunicorn + Uvicorn workers** (prod).
- **Pydantic v2** — DTO/схемы; **pydantic-settings** — конфигурация.
- **OpenAPI** генерируется автоматически (NFR-8.3).

## 4. СУБД и доступ к данным

- **SQLAlchemy 2.0** (async) + драйвер **`asyncpg`**; миграции — **Alembic**.
- Операционный стор — **PostgreSQL** (D-10).
- **Oracle/MSSQL** — внешние цели интеграции; при прямой интеграции используются
  SQLAlchemy-dialects/драйверы (`oracledb`, `pyodbc`).

> **Изменение относительно Rust-плана:** в Python ORM **поддерживает и Oracle, и
> MSSQL**. Это снимает прежнее техническое ограничение — при необходимости наш
> стор **может** быть развёрнут и на Oracle/MSSQL (потенциальная ревизия D-10).
> По умолчанию остаётся **PostgreSQL**.

## 5. Кэш, очередь, фоновые задачи

- **Redis** (`redis-py`, async) — кэш, сессии, очередь задач, pub/sub.
- Фоновые задачи: **Celery** (зрелость) или **ARQ** (async-native, на Redis) —
  выбор фиксируется в Phase 0.

## 6. Frontend

- **ReactJS** + **JavaScript** (без TypeScript, D-22), сборка — **Vite**.
- **TanStack Query** (сеть/кэш), **TanStack Table / AG Grid** + **виртуализация**.
- Серверная сортировка/фильтрация/пагинация и ленивая загрузка дерева — обязательны.
- Адаптив + **PWA** (основа мобильной версии, D-5).

## 7. Подключаемые интеграции (D-11)

- Python **extras** (`pip install .[hfm]`) + **entry points** для плагинов.
- В отличие от Rust cargo features, в Python возможен **рантайм-выбор** плагинов
  (проще; агентная модель — только для «тяжёлых»/изолируемых интеграций).
  Детали — `04-deployment-and-plugins.md`.

## 8. Безопасность

- Аутентификация: JWT (`PyJWT`/`python-jose`) или серверные сессии в Redis.
- Пароли пользователей: **argon2** (`argon2-cffi`/`pwdlib`) — односторонний хеш.
- **Креды интеграций** (вводятся через UI; логин/пароль/токен): **шифрование на
  приложении** (envelope, **AES-256-GCM**, `cryptography`); ключ-мастер (KEK) — в
  env/секрет-хранилище, **вне БД**. Детали — `05-security-and-governance.md` §5.
- AD/LDAP/SSO — отдельный адаптер (после MVP).

## 9. Наблюдаемость

- **`structlog`** (JSON-логи), **`prometheus-client`**, health-check.

## 10. Тестирование

- `pytest`, `pytest-asyncio`, `httpx` (async API-тесты), `hypothesis`
  (property-based: round-trip импорт/экспорт, diff), `testcontainers` (Postgres).

## 11. Качество кода

- **`ruff`** (lint + format), **`mypy`/`pyright`** (типы), **`pre-commit`**.

## 12. Контейнеризация

- Docker Compose: `frontend`, `backend`, `worker`, `postgres`, `redis`
  (+ опциональные `integration-*`). См. `04-deployment-and-plugins.md`.

## 13. Архитектура бэкенда (D-20)

**Модульный монолит + worker**: единое FastAPI-приложение, модули по bounded
contexts (`auth/metamodel/members/versions/imports/exports/notifications`),
отдельный `worker` для фоновых задач (очередь на Redis).
Интеграции — плагины (extras/entry points). Микросервисы — опциональная эволюция.
См. `07-modular-architecture.md`; структура — `02-workspace.md`.

## 14. Библиотеки и зависимости

Источник истины по зависимостям. Для **введённых** в проект зависимостей версии —
**фактические** (`pyproject.toml`/`uv.lock`, `package.json`/`package-lock.json`);
для остальных — ориентир (статус `план`). Сверка состояния проекта с этой таблицей —
**обязательна** (см. `.rules`).

### 14.1. Backend (Python)

| Библиотека          | Где используется                       | Версия  | Лицензия             | Статус      |
| ------------------- | -------------------------------------- | ------- | -------------------- | ----------- |
| fastapi             | Backend: HTTP API                      | 0.165   | MIT                  | ✅          |
| uvicorn             | Backend: ASGI-сервер (dev/worker)      | 0.54    | BSD-3-Clause         | ✅          |
| gunicorn            | Backend: процесс-менеджер (prod)       | ~23.0   | MIT                  | план        |
| pydantic            | Backend: DTO/валидация                 | 2.14    | MIT                  | ✅          |
| pydantic-settings   | Backend: конфигурация                  | 2.16    | MIT                  | ✅          |
| sqlalchemy[asyncio] | Backend: ORM (async)                   | 2.1     | MIT                  | ✅          |
| greenlet            | Backend: рантайм SQLAlchemy async      | 3.5     | MIT                  | ✅ (транз.) |
| asyncpg             | Backend: драйвер PostgreSQL            | 0.32    | Apache-2.0           | ✅          |
| alembic             | Backend: миграции                      | 1.20    | MIT                  | ✅          |
| redis               | Backend/worker: клиент Redis           | 8.2     | MIT                  | ✅          |
| celery              | worker: очередь задач (или ARQ)        | ~5.4    | BSD-3-Clause         | план        |
| arq                 | worker: очередь задач (альт., async)   | ~0.26   | MIT                  | план        |
| structlog           | Backend/worker: логирование            | 26.1    | Apache-2.0 / MIT     | ✅          |
| prometheus-client   | Backend: метрики                       | ~0.21   | Apache-2.0           | план        |
| opentelemetry-sdk   | Backend/worker: трейсинг               | ~1.29   | Apache-2.0           | план        |
| PyJWT               | Backend: JWT                           | ~2.10   | MIT                  | план        |
| argon2-cffi         | Backend: хеш паролей                   | ~23.1   | MIT                  | план        |
| pwdlib              | Backend: хеширование (обёртка)         | ~0.2    | MIT                  | план        |
| cryptography        | Backend: шифрование секретов (AES-GCM) | ~46.0   | Apache-2.0 / BSD-3-Clause | план   |
| python-multipart    | Backend: загрузка файлов               | ~0.0.20 | Apache-2.0           | план        |
| httpx               | Backend/тесты: HTTP-клиент             | 0.28    | BSD-3-Clause         | ✅ (test)   |
| openpyxl            | Backend: Excel (запись/чтение)         | ~3.1    | MIT                  | план        |
| python-calamine     | Backend: Excel (быстрое чтение)        | ~0.3    | MIT                  | план        |
| lxml                | Backend: XML (парсинг/генерация)       | ~5.3    | BSD-3-Clause         | план        |
| defusedxml          | Backend: безопасный XML                | ~0.7    | PSF-2.0              | план        |
| lark                | shared/expressions: парсер выражений   | ~1.2    | MIT                  | план        |
| simpleeval          | shared/expressions: (опц.) вычисление  | ~1.0    | MIT                  | план        |
| jsonschema          | Backend: валидация JSON-схем           | ~4.23   | MIT                  | план        |
| aiofiles            | Backend/worker: async файлы            | ~24.1   | Apache-2.0           | план        |
| oracledb            | интеграция: Oracle (extra)             | ~2.5    | Apache-2.0 / UPL-1.0 | план        |
| pyodbc              | интеграция: MSSQL (extra)              | ~5.2    | MIT                  | план        |
| pytest              | тесты                                  | 9.2     | MIT                  | ✅          |
| pytest-asyncio      | тесты                                  | 1.5     | Apache-2.0           | ✅          |
| hypothesis          | тесты (property-based)                 | ~6.122  | MPL-2.0              | план        |
| testcontainers      | тесты (интеграционные)                 | ~4.9    | MIT                  | план        |
| ruff                | качество кода (lint/format)            | 0.17    | MIT                  | ✅          |
| import-linter       | качество кода (границы модулей)        | 2.17    | BSD-2-Clause         | ✅          |
| grimp               | import-linter: граф импортов (транз.)  | 3.20    | BSD-2-Clause         | ✅ (транз.) |
| mypy                | качество кода (типы)                   | ~1.13   | MIT                  | план        |
| pyright             | качество кода (типы)                   | ~1.1    | MIT                  | план        |
| pre-commit          | качество кода (хуки)                   | ~4.0    | MIT                  | план        |
| uv                  | управление зависимостями               | 0.12    | Apache-2.0 / MIT     | ✅          |
| uv_build            | backend: build backend (сборка пакета) | 0.12    | Apache-2.0 / MIT     | ✅          |

> `import-linter` (dev) тянет транзитивные `rich` (MIT), `markdown-it-py` (MIT),
> `mdurl` (MIT) — используются только в инструментах разработки.

### 14.2. Frontend (npm)

| Библиотека            | Где используется               | Версия | Лицензия   | Статус |
| --------------------- | ------------------------------ | ------ | ---------- | ------ |
| react                 | Frontend: UI                   | 19.3   | MIT        | ✅     |
| react-dom             | Frontend: рендер               | 19.3   | MIT        | ✅     |
| vite                  | Frontend: сборка               | 8.3    | MIT        | ✅     |
| @vitejs/plugin-react  | Frontend: сборка (React)       | 6.3    | MIT        | ✅     |
| @tanstack/react-query | Frontend: сеть/кэш             | 5.108  | MIT        | ✅     |
| @tanstack/react-table | Frontend: таблицы              | ~8.20  | MIT        | план   |
| ag-grid-community     | Frontend: грид (виртуализация) | ~33    | MIT        | план   |
| react-router-dom      | Frontend: роутинг              | ~7.0   | MIT        | план   |
| axios                 | Frontend: HTTP-клиент          | 1.21   | MIT        | ✅     |
| zustand               | Frontend: состояние            | ~5.0   | MIT        | план   |
| antd                  | Frontend: UI-компоненты        | 6.7    | MIT        | ✅     |
| tailwindcss           | Frontend: стили                | ~3.4   | MIT        | план   |
| vite-plugin-pwa       | Frontend: PWA                  | ~0.21  | MIT        | план   |
| dayjs                 | Frontend: даты                 | ~1.11  | MIT        | план   |
| zod                   | Frontend: валидация форм       | ~3.24  | MIT        | план   |
| eslint                | Frontend: линт                 | ~9.15  | MIT        | план   |
| prettier              | Frontend: формат               | ~3.4   | MIT        | план   |
| vitest                | Frontend: тесты                | ~2.1   | MIT        | план   |
| @playwright/test      | Frontend: e2e                  | ~1.49  | Apache-2.0 | план   |

### 14.3. Инфраструктура

| Компонент               | Где используется         | Версия  | Лицензия                             | Статус |
| ----------------------- | ------------------------ | ------- | ------------------------------------ | ------ |
| python                  | backend: рантайм (образ) | 3.13    | PSF-2.0                              | ✅     |
| node                    | frontend: сборка (образ) | 24      | MIT                                  | ✅     |
| postgres                | операционный стор        | 18      | PostgreSQL License                   | ✅     |
| redis                   | кэш/очередь/pub-sub      | 8       | AGPLv3 (копилефт) — выбран, см. D-21 | ✅     |
| nginx                   | раздача SPA              | 1.27    | BSD-2-Clause                         | ✅     |
| docker (engine/compose) | контейнеры               | 29 / v5 | Apache-2.0                           | ✅     |

**Примечания по лицензиям:** Redis — выбран **Redis 8** с лицензией **AGPLv3**
(копилефт; используется как отдельный сервис без модификации — см. D-21). Вариант
**Valkey** (BSD-3-Clause) рассматривался и отклонён.
`MPL-2.0` (hypothesis) — слабый копилефт, допустим для dev-зависимости.

**PostgreSQL:** берём текущий стабильный мажор (**18**). Новейший мажор (19, 2026)
можно взять при подтверждении — после проверки поддержки драйвером/ORM.
