# DESIGN.md — Approval Service

## Модель данных

### approval_requests

| Поле | Тип SQL | Python | Описание |
|------|---------|--------|----------|
| id | UUID | `Mapped[uuid.UUID]` | PK |
| workspace_id | VARCHAR(255) | `Mapped[str]` | Рабочее пространство (index) |
| source_type | VARCHAR(50) | `Mapped[str]` | publication / scenario / edit / external |
| source_id | VARCHAR(255) | `Mapped[str]` | Внешний ID |
| title | VARCHAR(500) | `Mapped[str]` | Название |
| description | TEXT | `Mapped[Optional[str]]` | Описание |
| reviewer_user_ids | TEXT | `Mapped[Optional[str]]` | JSON-массив строк |
| status | VARCHAR(20) | `Mapped[str]` | `ApprovalRequestStatus` enum |
| idempotency_key | VARCHAR(255) | `Mapped[Optional[str]]` | Unique, index |
| created_by | VARCHAR(255) | `Mapped[str]` | Внешний ID пользователя |
| created_at | TIMESTAMPTZ | `Mapped[datetime]` | |
| updated_at | TIMESTAMPTZ | `Mapped[datetime]` | |

Статусы (enum `ApprovalRequestStatus`):
- `pending` — создана, ожидает решения
- `approved` — согласовано (финальный)
- `rejected` — отклонено (финальный)
- `cancelled` — отменено (финальный)

Свойство `is_final` возвращает `True` для approved, rejected, cancelled.

### decisions

| Поле | Тип | Описание |
|------|-----|----------|
| id | UUID | PK |
| request_id | UUID (FK → approval_requests) | |
| user_id | VARCHAR(255) | Кто принял решение |
| decision_type | VARCHAR(20) | approve / reject / cancel |
| comment | TEXT | Комментарий (approve) |
| reason | TEXT | Причина (reject / cancel) |
| created_at | TIMESTAMPTZ | |

### event_log

| Поле | Тип | Описание |
|------|-----|----------|
| id | UUID | PK |
| event_type | VARCHAR(100) | Тип события (index) |
| aggregate_type | VARCHAR(50) | Тип агрегата |
| aggregate_id | VARCHAR(255) | ID агрегата (index) |
| payload | TEXT | JSON (без секретов) |
| created_at | TIMESTAMPTZ | |

## Границы сервиса

Сервис отвечает **только за процесс согласования**.

**Внутри:**
- Создание заявок на согласование по внешним идентификаторам (`sourceId`, `sourceType`)
- Принятие решений (approve / reject / cancel) с валидацией статусов
- Запись решений и аудит-лог событий
- Идемпотентность создания через `Idempotency-Key`

**Снаружи (передаются как внешние ID):**
- Пользователи, workspace'ы — внешние идентификаторы
- Публикации, сценарии, edit'ы — `sourceId` без внутренней валидации
- Права доступа — заглушка (X-User-Id + X-User-Roles)

## Архитектура

```
Router (thin) → Service (business logic) → Models (SQLAlchemy) + EventLog
```

- **Routers** — только HTTP: парсинг параметров, проверка permissions через `require_permission()`, делегирование в сервис
- **Services** — бизнес-логика: создание, решения, идемпотентность, event_log
- **Models** — SQLAlchemy 2.0 Mapped-стиль
- **Schemas** — Pydantic v2 с camelCase alias_generator

## Обработка повторов (Idempotency)

- Клиент передаёт заголовок `Idempotency-Key`
- При создании заявки сервис ищет запись с таким key + workspace_id
- Если найдена — возвращается существующая (201)
- Если не найдена — создаётся новая, key сохраняется
- `UNIQUE` constraint на `idempotency_key` защищает от гонок на уровне БД

## События / Интеграции

Все изменения фиксируются в таблице `event_log`:
- `approval_request.created` — создание заявки
- `approval_request.approved` — согласование
- `approval_request.rejected` — отклонение
- `approval_request.cancelled` — отмена

**Payload всегда без секретов** — санитизация через `_sanitise_payload()`.

Для production: заменить прямую запись в БД на outbox-паттерн + Kafka/RabbitMQ, чтобы внешние сервисы (уведомления, аудит, аналитика) подписывались на события.

## Известные компромиссы

1. **Auth-заглушка.** В реальном сервисе нужен JWT / OAuth2 с проверкой прав на конкретный workspace. Сейчас права передаются в заголовке `X-User-Roles`.

2. **SQLite в тестах.** Для тестов используется SQLite вместо PostgreSQL (быстрее, не требует внешней БД). Тип UUID прозрачно маппится через SQLAlchemy. Все тесты проходят на обеих СУБД.

3. **Нет пагинации.** `GET .../approval-requests` возвращает все записи. Для production нужен limit/offset.

4. **Нет outbox-паттерна.** События пишутся в ту же БД в той же транзакции. При высоких нагрузках — вынести в отдельный процесс с TTL.

5. **reviewerUserIds — TEXT.** Хранится как JSON-строка. Полноценная валидация ревьюверов требует внешнего сервиса пользователей.

6. **Нет rate limiting.** Сервис не защищён от burst'ов. Добавить middleware или API gateway.

7. **Модели — Mapped-стиль SQLAlchemy 2.0.** Используются аннотации `Mapped[type]` и `mapped_column()` вместо `Column`. Тип `UUID` маппится через стандартный `uuid.UUID` без привязки к диалекту PostgreSQL.
