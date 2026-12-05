# Архитектура: обзор

Статус: черновик, основан на решениях D-1…D-25 (см.
`../requirements/05-open-questions.md`).

## 1. Контекст (C4 Level 1)

```mermaid
graph TD
    User[Пользователь<br/>браузер / мобильный] --> MDM[Custom MDM<br/>серверное веб-приложение]
    Sources[Источники НСИ<br/>Excel / CSV / БД / системы] -->|входящие данные| MDM
    MDM -->|справочники / форматы| Targets[Целевые системы<br/>HFM / Planning / Essbase]
    MDM -->|вызов утилит Oracle| Utils[OutlineLoadUtility / jhat.bat / ...]
    Utils --> Targets
    MDM -. опционально: прямой доступ .-> ExtDB[(БД целевых систем<br/>Oracle / MSSQL)]
```

Ключевая идея — **MDM-хаб**: система принимает входящие НСИ, приводит их к
единой модели, управляет ими и **распределяет** справочники по целевым системам.

## 2. Поток MDM (hub-and-spoke)

```mermaid
graph LR
    S[Приём<br/>Ingestion] --> H[Гармонизация<br/>маппинг + валидация]
    H --> G[Управление<br/>версии + согласование]
    G --> D[Распределение<br/>Distribution]
    D --> T1[HFM]
    D --> T2[Planning]
    D --> T3[Essbase]
    D --> T4[Файл / обмен]
```

| Стадия            | Что происходит                                           | Требования        |
| ----------------- | -------------------------------------------------------- | ----------------- |
| **Приём**         | Чтение источников, предпросмотр, распознавание структуры | FR-15, FR-4       |
| **Гармонизация**  | Сопоставление, трансформация, валидация в целевую модель | FR-6, FR-7        |
| **Управление**    | Версии, снапшоты, аудит, согласование                    | FR-3, FR-9, FR-13 |
| **Распределение** | Формирование форматов и отдача в целевые системы         | FR-16, FR-17      |

## 3. Слоистая архитектура

```mermaid
graph TD
    UI[Web UI / SPA] --> API
    Ext[Внешние системы] --> API
    subgraph Server[Python-сервисы (FastAPI)]
      API[API-слой<br/>HTTP / REST] --> APP[Прикладной слой<br/>use-cases]
      APP --> DOM[Доменный слой<br/>модель и правила]
      APP --> INFRA[Инфраструктура<br/>репозитории, файлы, очереди]
      INFRA --> DB[(PostgreSQL<br/>операционный стор)]
      INFRA --> RD[(Redis<br/>кэш/сессии/очередь)]
      APP -. через порты .-> INTG[Слой интеграции<br/>лёгкие/прямые]
    end
    INTG --> UTIL[Штатные утилиты Oracle]
```

Правило зависимостей: `api → app → domain`, `infra`/`integration` реализуют порты
`app/domain`. Домен **не знает** про БД, HTTP, файлы и внешние системы.

## 4. Развёртывание (контейнеры)

Стек разворачивается целиком в контейнерах; ядро — всегда, интеграции — по выбору.

```mermaid
graph TD
    User[Пользователь<br/>браузер / мобильный] --> FE[frontend<br/>SPA / nginx]
    FE --> BE[backend<br/>FastAPI]
    BE --> DB[(postgres)]
    BE --> RD[(redis)]
    WK[worker<br/>фоновые задачи] --> DB
    WK --> RD
    WK -. опционально .-> AG[integration agents<br/>Oracle / HFM / Planning / Essbase]
    AG --> SYS[(целевые системы)]
    BE -. очередь .-> WK
```

| Контейнер       | Роль                                            | Обязателен |
| --------------- | ----------------------------------------------- | :--------: |
| `frontend`      | SPA (статика/nginx); адаптив + PWA              |     ✅     |
| `backend`       | API (FastAPI)                                   |     ✅     |
| `worker`        | Фоновые задачи: приём, отдача, diff, валидация  |     ✅     |
| `postgres`      | Операционный стор MDM                           |     ✅     |
| `redis`         | Кэш, сессии, очередь задач, pub/sub             |     ✅     |
| `integration-*` | Агенты интеграций (Oracle/HFM/Planning/Essbase) | по выбору  |

Детали — в [04-deployment-and-plugins.md](04-deployment-and-plugins.md).

## 5. Слой интеграции: default и опционально

- **Лёгкие интеграции (файлы/API)** входят в ядро **по умолчанию** и доступны
  всегда — это основа **MVP** (отдача справочников файлами).
- **Прямая интеграция** с приложениями Oracle — **после MVP**: как **плагин**
  (Python extras + entry points, рантайм) и/или агенты (`docker compose profiles`).

См. `04-deployment-and-plugins.md`.

## 6. Модульная архитектура (бэкенд)

Бэкенд — **модульный монолит + worker** (**D-20**): единое FastAPI-приложение с
модулями по bounded contexts и отдельный worker для фоновых задач. Микросервисы
**не** внедряем в MVP — оставляем путь к выделению сервисов
(см. `07-modular-architecture.md`).

```mermaid
graph TD
    FE[frontend] --> APP[backend (модульный монолит)]
    APP --> DB[(postgres)]
    APP --> RD[(redis)]
    APP -. очередь .-> WK[worker]
    WK --> DB
    WK --> RD
    APP -. plugins .-> SYS[(Oracle/HFM/Planning/Essbase)]
```

Детали и путь к сервисам — `07-modular-architecture.md`.

## 7. Сквозные аспекты (Cross-cutting)

| Аспект              | Реализация                                                       |
| ------------------- | ---------------------------------------------------------------- |
| Аутентификация      | JWT/сессии + Argon2; позже IdP (AD/LDAP/SSO)                     |
| Авторизация         | RBAC + scoped/attribute grants (`05-security-and-governance.md`) |
| Аудит               | Единая точка фиксации изменений в прикладном слое                |
| Логирование/метрики | Структурированные логи, метрики, health-check                    |
| Конфигурация        | env/конфиг-файл, секреты — вне кода                              |
| Секреты интеграций  | шифрование AES-256-GCM, ключ-мастер вне БД (D-23)                |
| Ошибки              | Единый тип ошибки домена + маппинг в HTTP/UI                     |
| Фоновые задачи      | Очередь на Redis, воркеры-контейнеры                             |

## 8. Открытые архитектурные вопросы

- **Q-C3c** — ✅ решено: свой стор — **только PostgreSQL**; Oracle/MSSQL — цели интеграции.
- **Q-C5** — ❓ Essbase: инструмент/формат обмена — **после MVP** → `03-hyperion-integration.md`.
- **Q-F6** — ❓ IdP (AD/LDAP/SSO) — **после MVP** (в MVP локальные) → `05-security-and-governance.md`.
- Прочие — закрыты; открыты **Q-H2…Q-H4** (очередь/схемы/агент) → `07-modular-architecture.md`.

## 9. Связанные документы

- Стек → [01-tech-stack.md](01-tech-stack.md)
- Структура кода → [02-workspace.md](02-workspace.md)
- Интеграция с Hyperion → [03-hyperion-integration.md](03-hyperion-integration.md)
- Развёртывание и плагины → [04-deployment-and-plugins.md](04-deployment-and-plugins.md)
- Безопасность и управление → [05-security-and-governance.md](05-security-and-governance.md)
- Шаблоны и выражения → [06-templates-and-computed.md](06-templates-and-computed.md)
- Модульная архитектура → [07-modular-architecture.md](07-modular-architecture.md)
