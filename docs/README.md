# Документация проекта Custom MDM

Кастомная MDM-система (Master Data Management) для ведения справочников
на проектах внедрения и модернизации Oracle Hyperion / Oracle EPM.

## Навигация

| Документ                                                                                         | Назначение                                            |
| ------------------------------------------------------------------------------------------------ | ----------------------------------------------------- |
| [requirements/00-vision-and-scope.md](requirements/00-vision-and-scope.md)                       | Видение, контекст, цели, границы (scope)              |
| [requirements/01-glossary.md](requirements/01-glossary.md)                                       | Глоссарий предметной области                          |
| [requirements/02-domain-model.md](requirements/02-domain-model.md)                               | Доменная модель: сущности и связи                     |
| [requirements/03-functional-requirements.md](requirements/03-functional-requirements.md)         | Функциональные требования (FR)                        |
| [requirements/04-non-functional-requirements.md](requirements/04-non-functional-requirements.md) | Нефункциональные требования (NFR)                     |
| [requirements/05-open-questions.md](requirements/05-open-questions.md)                           | Открытые вопросы и решения                            |
| [architecture/00-overview.md](architecture/00-overview.md)                                       | Архитектура: обзор и диаграммы                        |
| [architecture/01-tech-stack.md](architecture/01-tech-stack.md)                                   | Технологический стек и обоснование                    |
| [architecture/02-workspace.md](architecture/02-workspace.md)                                     | Структура проекта (Python)                            |
| [architecture/03-hyperion-integration.md](architecture/03-hyperion-integration.md)               | Интеграция с HFM/Planning/Essbase                     |
| [architecture/04-deployment-and-plugins.md](architecture/04-deployment-and-plugins.md)           | Развёртывание в контейнерах и подключаемые интеграции |
| [architecture/05-security-and-governance.md](architecture/05-security-and-governance.md)         | Безопасность и управление изменениями                 |
| [architecture/06-templates-and-computed.md](architecture/06-templates-and-computed.md)           | Шаблоны файлов и расчётные атрибуты                   |
| [architecture/07-modular-architecture.md](architecture/07-modular-architecture.md)               | Модульная архитектура и путь к сервисам               |
| [architecture/08-members-hierarchy.md](architecture/08-members-hierarchy.md)                     | Модуль members: операции с иерархией (трекер)         |
| [roadmap.md](roadmap.md)                                                                         | Высокоуровневый план и MVP                            |

## Статус

Этап **сбора требований завершён**: приняты решения **D-1…D-23**, MVP определён
(Phase 1 + Phase 2). Открытыми остаются не блокирующие вопросы — **Q-C5**
(обмен с Essbase, уточняется после MVP), **Q-C6** (источники входящих НСИ) и
**Q-H2…Q-H4** (очередь/схемы БД/агент Oracle). Полный реестр — в
[05-open-questions.md](requirements/05-open-questions.md). Начат **Phase 0** (фундамент):
подняты контейнеры (`postgres`, `redis`, `backend`, `frontend`) и health-check —
см. `deploy/` и `../README.md`.

## Соглашения

- Терминами предметной области (`справочник`, `измерение`, `элемент`)
  оперируем в русском написании, техническими сущностями кода — в английском.
- Идентификаторы требований стабильны: `FR-<группа>.<номер>`,
  `NFR-<группа>.<номер>`. При удалении требования номер не переиспользуется.
