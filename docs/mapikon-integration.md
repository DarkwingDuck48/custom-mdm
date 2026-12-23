# Интеграция Custom MDM в экосистему Мапикон

> **Статус:** проектное решение  
> **Дата:** 2026-12-22  
> **Репозиторий Custom MDM:** сторонний (не в монорепозитории Мапикона)  
> **Репозиторий Мапикон:** `mapikon/` (основной код + документация)

---

## 1. Контекст

Custom MDM — кастомная MDM-система (Master Data Management) для ведения справочников
на проектах внедрения и модернизации Oracle Hyperion / Oracle EPM (**HFM, Planning,
Essbase**). Строится как **MDM-хаб**: приём НСИ → гармонизация → управление
(версии, согласование) → распределение в целевые системы.

Мапикон — ETL-инструмент для бизнес-пользователей, позволяющий загружать,
трансформировать, сопоставлять и валидировать данные из различных источников
(Excel, CSV, OData 1C, PostgreSQL, Optimacros и др.).

Оба проекта разделяют общий стек: **Python 3.13+ / FastAPI + React / Ant Design +
PostgreSQL + Docker Compose**, что создаёт благоприятные условия для интеграции.

### 1.1. Ключевые решения по интеграции

| Решение | Значение |
|---|---|
| **MDM — runtime-плагин** | Отдельный Docker-образ, подключается к уже запущенному Мапикону |
| **Не требует пересборки Мапикона** | Максимум — перезапуск контейнеров (`docker compose up -d`) |
| **Единый `.docker.env`** | MDM использует тот же env-файл, что и backend Мапикона |
| **Отдельный репозиторий** | Custom MDM разрабатывается и собирается независимо |
| **Разработка MDM сейчас — независимо** | Интеграция проектируется сейчас, реализуется после выхода MDM на Phase 0 |

### 1.2. Комплементарность продуктов

Мапикон и Custom MDM не конкурируют, а **дополняют друг друга**:

- **Мапикон** — про ETL: загрузить данные из источника, трансформировать,
  сопоставить с целевой моделью, экспортировать.
- **Custom MDM** — про управление справочниками: версионирование, иерархии,
  согласование изменений, распределение справочников по целевым системам Hyperion.

**Сценарий совместной работы:** Мапикон загружает и сопоставляет данные →
передаёт нормализованные справочники в MDM → MDM управляет их версиями и
согласованием → отдаёт в HFM/Planning/Essbase. Либо наоборот: MDM хранит
эталонные справочники → Мапикон использует их как источник для ETL-процессов.

---

## 2. Архитектура интеграции

### 2.1. Режим работы: runtime-плагин

MDM выступает как **runtime-плагин** для Мапикона. Это означает:

- MDM разворачивается как **отдельный Docker-образ**
- Подключается к работающему инстансу Мапикона без пересборки образа backend Мапикона
- Взаимодействие — через REST API + единый nginx-шлюз
- UI встраивается в интерфейс Мапикона (пункт меню, страница плагина)
- Отключение плагина не ломает Мапикон — просто исчезает пункт меню

### 2.2. Схема контейнеров

```mermaid
graph TD
    subgraph "Мапикон (ядро, docker-compose)"
        FE[frontend<br/>nginx + SPA]
        API[backend<br/>FastAPI]
        DB[(PostgreSQL)]
        MQ[RabbitMQ]
        RD[(Redis)]
    end

    subgraph "MDM Plugin (отдельный образ)"
        MDM_FE[mdm-frontend<br/>nginx + SPA]
        MDM_API[mdm-backend<br/>FastAPI]
        MDM_DB[(PostgreSQL<br/>схема / отдельная БД)]
        MDM_RD[(Redis<br/>опционально)]
    end

    User -->|единое SPA| FE
    FE -->|/api/v1/*| API
    FE -->|/api/v1/mdm/* через nginx| MDM_API
    FE -->|/mdm/* статика| MDM_FE

    API -->|health-check / прокси| MDM_API
    MDM_API --> DB
    MDM_API --> RD
    MDM_API --> MQ
```

### 2.3. Коммуникация

| Канал | Направление | Протокол |
|---|---|---|
| Frontend Мапикона → MDM API | Через nginx (единый шлюз) | REST / HTTPS |
| Backend Мапикона → MDM API | Прямой HTTP (внутренняя сеть Docker) | REST / HTTP |
| Аутентификация | Единый JWT-секрет из `.docker.env` | Bearer token |
| UI MDM | Отдельное SPA, встроенное через iframe | Прокси через nginx |
| Обнаружение плагина | Health-check `/plugin/manifest` | REST, GET |

### 2.4. Поток данных при интеграции

```mermaid
sequenceDiagram
    participant U as Пользователь
    participant Nginx as Nginx (Мапикон)
    participant FE as Frontend Мапикона
    participant API as Backend Мапикона
    participant MDM as MDM Backend

    Note over API,MDM: 1. Запуск контейнеров
    API->>MDM: GET /plugin/manifest (на старте + каждые 30с)
    MDM-->>API: manifest: routes, menu_items, i18n

    Note over FE,API: 2. UI загружает плагины
    FE->>API: GET /api/v1/plugins/manifest
    API-->>FE: {mdm: {menu_items, routes, i18n}}
    FE->>FE: Добавляет пункты меню и маршруты

    Note over U,FE: 3. Работа с MDM
    U->>FE: Переход в раздел "Справочники MDM"
    FE->>Nginx: GET /mdm/ (страница MDM)
    Nginx->>MDM_FE: прокси на MDM frontend
    MDM_FE-->>U: MDM SPA (в iframe)

    Note over MDM: 4. API-запросы из интерфейса MDM
    MDM_FE->>Nginx: POST /api/v1/mdm/members
    Nginx->>MDM_API: прокси на MDM backend
    MDM_API-->>Nginx: response
    Nginx-->>MDM_FE: response
```

---

## 3. Компоненты интеграции

### 3.1. Со стороны Мапикона

#### 3.1.1. Nginx (единый шлюз)

**Файл:** `frontend/nginx.conf.template`

Добавляются location-блоки для проксирования запросов к MDM:

```nginx
# Плагин MDM — API
location /api/v1/mdm/ {
    proxy_pass http://${MDM_BACKEND_HOST:-mdm-backend}:${MDM_BACKEND_PORT:-8001}/api/v1/;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    # Пробрасываем токен аутентификации
    proxy_pass_header Authorization;
}

# Статика MDM UI
location /mdm/ {
    proxy_pass http://${MDM_FRONTEND_HOST:-mdm-frontend}:${MDM_FRONTEND_PORT:-80};
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_intercept_errors on;
    error_page 502 503 504 /mdm-unavailable.html;
}
```

#### 3.1.2. Plugin Registry (новый модуль)

**Файл:** `backend/src/core/plugin_registry.py`

Сервис, который при старте Мапикона (и по расписанию) опрашивает известные
endpoint-ы плагинов, получает их манифест и кэширует для фронтенда.

**Функции:**
- `discover_plugins(plugin_urls: list[str])` — опрос плагинов
- `get_manifest() -> dict` — отдача списка активных плагинов для фронтенда
- Прокси-роутинг (опционально, может быть полностью на nginx)

**API-эндпоинт (добавляется в ядро Мапикона):**

```
GET /api/v1/plugins/manifest
```

Возвращает:

```json
{
  "plugins": {
    "custom-mdm": {
      "name": "custom-mdm",
      "version": "0.1.0",
      "description": "Master Data Management для справочников Oracle EPM",
      "menu_items": [
        {
          "key": "mdm",
          "label": "common:header.mdm",
          "icon": "DatabaseOutlined",
          "children": [
            { "key": "mdm-models", "label": "common:header.mdm_models", "path": "/mdm/models", "permission": "mdm:models:view" },
            { "key": "mdm-members", "label": "common:header.mdm_members", "path": "/mdm/members", "permission": "mdm:members:view" }
          ]
        }
      ],
      "i18n": {
        "en": { "header.mdm": "MDM Directories", "header.mdm_models": "Metamodel", "header.mdm_members": "Members" },
        "ru": { "header.mdm": "Справочники MDM", "header.mdm_models": "Метамодель", "header.mdm_members": "Элементы" }
      }
    }
  }
}
```

#### 3.1.3. Frontend — динамический UI

**Файлы:** `frontend/src/App.jsx`, `frontend/src/components/CustomHeaders.jsx`

Основные изменения:

1. **Загрузка списка плагинов** при старте (после аутентификации)
2. **Динамическое построение пунктов меню** — данные из манифеста плагина
3. **Страница-обёртка PluginPage** — iframe или динамический импорт для отображения
   UI плагина
4. **Подгрузка i18n-ключей** плагина в общий словарь i18next

```jsx
// Псевдокод маршрута в App.jsx
<Route path="/mdm/*" element={<PluginPage pluginName="mdm" />} />
```

```jsx
// Псевдокод динамического пункта меню в CustomHeaders.jsx
const pluginMenuItems = plugins.map(p => ({
  key: p.name,
  icon: <DatabaseOutlined />,
  label: t(`plugins.${p.name}.title`),
  children: p.menu_items[0]?.children?.map(item => ({
    key: item.key,
    label: <Link to={item.path}>{t(`plugins.${p.name}.${item.label}`)}</Link>,
  })),
}))
```

#### 3.1.4. Переменные окружения

Добавляются в существующий `.docker.env`:

```
# MDM Plugin
MDM_BACKEND_HOST=mdm-backend
MDM_BACKEND_PORT=8001
MDM_FRONTEND_HOST=mdm-frontend
MDM_FRONTEND_PORT=80
```

#### 3.1.5. Docker Compose

В `docker-compose.full.yml` добавляются сервисы MDM с профилем для
опционального запуска:

```yaml
mdm-backend:
    profiles: ["full", "mdm"]
    image: ${MDM_IMAGE:-registry.korus.ru/mapikon-mdm:latest}
    env_file:
      - ./backend/.docker.env
    environment:
      MDM_DATABASE_URL: ${MDM_DATABASE_URL}
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_started
    networks:
      - mapikon
    restart: unless-stopped

  mdm-frontend:
    profiles: ["full", "mdm"]
    image: ${MDM_FRONTEND_IMAGE:-registry.korus.ru/mapikon-mdm-frontend:latest}
    depends_on:
      - mdm-backend
    networks:
      - mapikon
    restart: unless-stopped
```

---

### 3.2. Со стороны Custom MDM

#### 3.2.1. Plugin Manifest (обязательный endpoint)

**Файл:** `backend/src/mdm/plugin/manifest.py`

Эндпоинт, через который Мапикон обнаруживает плагин и получает его описание:

```python
@router.get("/plugin/manifest")
async def get_manifest():
    return {
        "name": "custom-mdm",
        "version": "0.1.0",
        "description": "Master Data Management для справочников Oracle EPM",
        "api_prefix": "/api/v1",
        "health_url": "/health",
        "menu_items": [...],
        "routes": [
            {"method": "GET", "path": "/mdm/models"},
            {"method": "POST", "path": "/mdm/models"},
            {"method": "GET", "path": "/mdm/models/{id}"},
            # ... полный список маршрутов MDM
        ],
        "i18n": {
            "en": {...},
            "ru": {...},
        },
    }
```

#### 3.2.2. Аутентификация (приём JWT от Мапикона)

**Файл:** `backend/src/mdm/platform/auth.py`

Middleware, принимающий Bearer-токен, который выдал Мапикон. Валидация — через
общий `JWT_SECRET` из `.docker.env`:

```python
# Псевдокод
JWT_SECRET = os.getenv("JWT_SECRET")  # тот же, что в Мапиконе

async def verify_mapikon_token(token: str) -> dict:
    """Валидирует JWT, выданный Мапиконом."""
    payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    return payload  # содержит user_id, roles, permissions
```

**Варианты аутентификации (по приоритету):**

| Вариант | Описание | Сложность |
|---|---|---|
| 1. Общий `JWT_SECRET` | MDM валидирует тот же JWT, что выдал Мапикон | ★☆☆ |
| 2. Проброс через nginx | nginx пробрасывает заголовок `Authorization` | ★☆☆ |
| 3. verify через API Мапикона | `GET /api/v1/auth/verify` | ★★☆ |
| 4. Единый IdP | SSO через внешнего провайдера (после MVP) | ★★★ |

**Рекомендация:** Вариант 1 (общий JWT_SECRET) — минимальные изменения, максимальная
совместимость.

#### 3.2.3. Фронтенд (отдельное SPA, встраиваемое в Мапикон)

MDM-frontend собирается как самостоятельное SPA. При интеграции:

- Собирается в Docker-образ с nginx (аналогично frontend Мапикона)
- Раздаётся через nginx MDM по пути `/mdm/*`
- Если нужно отображать MDM UI в iframe Мапикона — не требуется специальных
  изменений, SPA работает независимо
- Если MDM должен быть частью единого SPA (микрофронтенд) — потребуется
  доработка в будущем

**Development-mode:** MDM-frontend может запускаться отдельно через `npm run dev`.

#### 3.2.4. База данных

**Варианты размещения данных MDM (на выбор):**

| Вариант | Описание | Когда выбрать |
|---|---|---|
| **Общая БД (схема `mdm`)** | Таблицы MDM в той же PostgreSQL, что и Мапикон, в отдельной схеме | Если нужны JOIN между данными Мапикона и MDM |
| **Отдельная БД** | Свой PostgreSQL (или отдельная БД в том же инстансе) | Если требуется полная изоляция |
| **Своя БД в отдельном контейнере** | Контейнер `mdm-db` в compose | Если БД разворачивается вместе с MDM |

В любом варианте MDM может читать переменные `POSTGRES_*` из `.docker.env`
Мапикона, либо свои `MDM_*` переменные.

#### 3.2.5. Очередь и фоновые задачи

MDM может использовать **тот же RabbitMQ**, что и Мапикон — переменные
`RABBITMQ_*` доступны из единого `.docker.env`. Это позволяет:

- MDM ставить задачи в очередь Мапикона (и наоборот)
- Единая точка мониторинга очередей
- Не разворачивать второй брокер

Если MDM использует Redis для очереди (Q-H2 ещё открыт), можно использовать
общий Redis Мапикона — переменные `REDIS_HOST`, `REDIS_PORT` и пароль
из `.docker.env`.

---

## 4. Изменения в Custom MDM для поддержки интеграции

### 4.1. Новые файлы/модули

```
backend/src/mdm/
├── plugin/
│   ├── __init__.py
│   ├── manifest.py          # endpoint /plugin/manifest
│   └── mapikon_auth.py      # middleware для JWT Мапикона
```

### 4.2. Изменения в существующих файлах

| Файл | Изменение |
|---|---|
| `backend/src/mdm/main.py` | Добавить `plugin_router` в app; настройка CORS для `MAPIKON_HOST` |
| `backend/src/mdm/platform/auth.py` | Добавить провайдер аутентификации для JWT Мапикона |
| `backend/pyproject.toml` | Зависимость `pyjwt` (та же версия, что в Мапиконе) |
| `frontend/src/main.jsx` | Минимальные изменения — standalone-режим |

### 4.3. Конфигурация (переменные окружения)

MDM считывает из `.docker.env` (общего с Мапиконом):

```
# От Мапикона (обязательные для интеграции)
JWT_SECRET=<общий секрет для валидации токенов>

# Инфраструктура (общая с Мапиконом, опционально)
REDIS_HOST=redis
REDIS_PORT=6379
RABBITMQ_HOST=rabbitmq
RABBITMQ_PORT=5672

# Специфичные для MDM
MDM_DATABASE_URL=postgresql+asyncpg://PROTOETL:...@db:5432/PROTOETL?options=-csearch_path%3Dmdm
MDM_SCHEMA=mdm
MDM_WORKER_CONCURRENCY=2
```

### 4.4. Dockerfile

MDM использует стандартный multi-stage build, как и Мапикон:

```dockerfile
# backend/Dockerfile (существующий, изменений не требуется)
FROM python:3.13-slim-bookworm AS builder
# ... установка uv, sync зависимостей

FROM python:3.13-slim-bookworm
COPY --from=builder /app /app
CMD ["uv", "run", "uvicorn", "src.mdm.main:app", "--host", "0.0.0.0"]
```

```dockerfile
# frontend/Dockerfile (существующий, изменений не требуется)
FROM node:22-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
CMD ["nginx", "-g", "daemon off;"]
```

---

## 5. План внедрения (checklist)

### Этап 0. Проектирование (текущий)

- [x] Определён режим интеграции: runtime-плагин
- [x] Определён протокол: REST API + единый nginx
- [x] Определена аутентификация: общий JWT_SECRET
- [x] Определён состав пакета MDM: backend + frontend + manifest

### Этап 1. Подготовка Custom MDM

- [ ] Реализовать endpoint `/plugin/manifest`
- [ ] Реализовать middleware для валидации JWT от Мапикона
- [ ] Убедиться, что MDM может запускаться standalone (через `create_standalone_app()`)
- [ ] Проверить совместимость зависимостей с Мапиконом (pyjwt, SQLAlchemy, etc.)
- [ ] Собрать Docker-образ и опубликовать в registry
- [ ] Написать тест: manifest endpoint

### Этап 2. Подготовка Мапикона

- [ ] Создать `backend/src/core/plugin_registry.py`
- [ ] Добавить endpoint `GET /api/v1/plugins/manifest`
- [ ] Добавить location `/api/v1/mdm/` в `nginx.conf.template`
- [ ] Добавить location `/mdm/` в `nginx.conf.template`
- [ ] Добавить страницу заглушку для неактивного плагина (`mdm-unavailable.html`)
- [ ] Добавить переменные `MDM_*` в `.docker.env`
- [ ] Добавить компонент `PluginPage.jsx` (iframe-обёртка)
- [ ] Модифицировать `CustomHeaders.jsx` для динамических пунктов меню
- [ ] Добавить маршрут в `App.jsx`

### Этап 3. Docker Compose

- [ ] Добавить сервисы `mdm-backend` и `mdm-frontend` в `docker-compose.full.yml`
- [ ] Настроить профили (`profiles: ["full", "mdm"]`)
- [ ] Проверить сетевую связность: Мапикон → MDM
- [ ] Проверить проброс JWT через nginx
- [ ] Написать restart-скрипт: `docker compose --profile mdm up -d --no-recreate`

### Этап 4. Тестирование интеграции

- [ ] MDM не запущен → Мапикон работает, пункт меню не отображается
- [ ] MDM запущен → меню появляется, API отвечает
- [ ] Аутентификация: токен Мапикона работает на MDM API
- [ ] UI: iframe корректно отображает MDM SPA
- [ ] Graceful shutdown: остановка MDM → Мапикон продолжает работать
- [ ] Load test: MDM под нагрузкой не влияет на производительность Мапикона

---

## 6. Риски и ограничения

| ID | Риск | Митигация |
|---|---|---|
| RI-1 | Расхождение версий JWT-секрета между Мапиконом и MDM | Единый `.docker.env` — секрет задаётся один раз |
| RI-2 | MDM может «упасть» и создать впечатление проблемы Мапикона | Graceful fallback на фронтенде; страница-заглушка |
| RI-3 | Конфликты зависимостей Python между пакетами | Независимые образы, конфликтов нет; при entry-point плагине — проверка через `pip check` |
| RI-4 | Несовместимость версий React/Ant Design между SPA | MDM SPA изолирован в iframe, темы/версии не влияют друг на друга |
| RI-5 | Производительность nginx при проксировании двух SPA | nginx справляется с tens of thousands RPS; нагрузка низкая |
| RI-6 | Безопасность: MDM получает доступ к данным Мапикона через общую БД | MDM использует отдельную схему/БД; доступ только через свой API |

---

## 7. Связанные документы

- **Custom MDM:** `architecture/00-overview.md` — общая архитектура
- **Custom MDM:** `architecture/04-deployment-and-plugins.md` — развёртывание в контейнерах
- **Custom MDM:** `architecture/07-modular-architecture.md` — модульная архитектура
- **Custom MDM:** `architecture/05-security-and-governance.md` — роли, права, аутентификация
- **Custom MDM:** `roadmap.md` — план развития MDM
- **Мапикон:** `.rules` (mapikon) — правила проекта, архитектура, стек
- **Мапикон:** `nginx.conf.template` — конфигурация nginx

---

## 8. Принятые решения (Custom MDM — дополнение)

| ID | Решение | Обоснование |
|---|---|---|
| **D-MI-1** | MDM подключается как runtime-плагин через отдельный Docker-образ | Независимая разработка, развёртывание и версионирование |
| **D-MI-2** | Аутентификация — через общий JWT-секрет из `.docker.env` | Минимум изменений, максимум совместимости |
| **D-MI-3** | UI MDM встраивается в Мапикон через iframe | Изоляция версий React/Ant Design, простота реализации |
| **D-MI-4** | Nginx — единый шлюз для API и UI плагина | Минимум изменений в backend Мапикона; отказоустойчивость |
| **D-MI-5** | MDM использует общую БД (схема `mdm`) или свою — по выбору | Гибкость: если нужны JOIN — общая; если изоляция — отдельная |
| **D-MI-6** | MDM использует общий RabbitMQ/Redis Мапикона (опционально) | Единая инфраструктура; можно отключить и использовать свои |

---

## 9. Эволюция интеграции

Интеграция может развиваться поэтапно:

```mermaid
graph LR
    M0[Phase 0<br/>Отдельный Standalone] --> M1[Phase 1<br/>Runtime-плагин<br/>через nginx + iframe]
    M1 --> M2[Phase 2<br/>Микрофронтенд<br/>Module Federation]
    M2 --> M3[Phase 3<br/>Entry-point плагин<br/>единый процесс]
```

- **Phase 0 (сейчас):** MDM разрабатывается независимо, без интеграции
- **Phase 1 (MVP интеграции):** Работа через nginx + iframe (описано в этом документе)
- **Phase 2:** Module Federation — единое SPA, общая тема, один bundle
- **Phase 3:** Если потребуется тесная интеграция — entry-point плагин (Python, единый процесс, ACID)