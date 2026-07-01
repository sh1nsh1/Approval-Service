# Approval Service

Backend-сервис для согласования контента перед публикацией.

## Технологии

- **Python 3.12** + **FastAPI**
- **PostgreSQL** (через SQLAlchemy 2.0 Mapped-стиль)
- **Alembic** для миграций
- **Docker** / **docker-compose** для локального запуска
- **pytest** + **httpx** для тестов

## Архитектура

```
app/
├── main.py              # FastAPI приложение
├── config.py            # Настройки (pydantic-settings)
├── database.py          # SQLAlchemy engine / session
├── auth.py              # Auth-заглушка (X-User-Id, X-User-Roles)
├── dependencies.py      # Idempotency-Key dependency
├── events.py            # Event-лог с санитизацией
├── models/
│   └── approval.py      # SQLAlchemy модели + ApprovalRequestStatus enum
├── schemas/
│   └── approval.py      # Pydantic схемы (camelCase ↔ snake_case)
├── services/
│   └── approval_service.py  # Бизнес-логика
└── routers/
    ├── health.py        # /health, /ready
    └── approval.py      # HTTP-обработчики (thin)
migrations/
└── versions/
    └── 0001_initial.py  # Начальная миграция
```

## Быстрый старт

### Локально (без Docker)

```bash
# Установка зависимостей
pip install .

# Для разработки (включая тесты)
pip install ".[dev]"

# Запуск миграций
alembic upgrade head

# Запуск сервера
uvicorn app.main:app --reload
```

### Через Docker Compose

```bash
docker compose up --build -d
```

Сервис будет доступен на `http://localhost:8000`.

Документация API: `http://localhost:8000/docs`.

## API Endpoints

| Method | Path | Описание |
|--------|------|----------|
| GET | `/health` | Проверка здоровья |
| GET | `/ready` | Проверка готовности |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests` | Создать заявку (201) |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests` | Список заявок |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}` | Получить заявку |
| POST | `.../approve` | Согласовать |
| POST | `.../reject` | Отклонить |
| POST | `.../cancel` | Отменить |

## Формат запросов и ответов

### Создание заявки

```json
// POST /api/v1/workspaces/{id}/approval-requests
{
  "sourceType": "publication",
  "sourceId": "pub_123",
  "title": "Instagram reel draft",
  "description": "Needs final approval",
  "reviewerUserIds": ["usr_1", "usr_2"]
}
```

`sourceType`: `publication`, `scenario`, `edit` или `external`.

### Решения

```json
// POST .../approve  { "comment": "Approved" }
// POST .../reject   { "reason": "Brand tone is wrong" }
// POST .../cancel   { "reason": "Draft was removed" }
```

### Ответ

```json
{
  "id": "uuid",
  "workspace_id": "ws_1",
  "source_type": "publication",
  "source_id": "pub_123",
  "title": "Instagram reel draft",
  "description": "Needs final approval",
  "reviewer_user_ids": ["usr_1", "usr_2"],
  "status": "pending",
  "created_by": "usr_admin",
  "created_at": "2025-07-01T12:00:00Z",
  "updated_at": "2025-07-01T12:00:00Z",
  "decisions": []
}
```

Статусы: `pending` → `approved` | `rejected` | `cancelled`.

## Аутентификация (stub)

Для локального запуска используется заглушка аутентификации через HTTP-заголовки:

| Заголовок | Значение | Описание |
|-----------|----------|---------|
| `X-User-Id` | `usr_1` | Идентификатор пользователя |
| `X-User-Roles` | `approval:read,approval:create,...` | Разрешённые действия |

### Действия (permissions)

| Действие | Где нужно |
|----------|-----------|
| `approval:read` | Чтение заявок (GET) |
| `approval:create` | Создание заявки (POST) |
| `approval:decide` | Approve / Reject |
| `approval:cancel` | Cancel |

Пример запроса:

```bash
curl -X POST http://localhost:8000/api/v1/workspaces/ws_1/approval-requests \
  -H "X-User-Id: usr_admin" \
  -H "X-User-Roles: approval:read,approval:create,approval:decide,approval:cancel" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: my-unique-key" \
  -d '{
    "sourceType": "publication",
    "sourceId": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewerUserIds": ["usr_1", "usr_2"]
  }'
```

## Идемпотентность

Для предотвращения дублирования используется заголовок `Idempotency-Key`.
При повторном запросе с тем же ключом возвращается существующая заявка с кодом 201 (дубль не создаётся).

## Тестирование

```bash
# Установка dev-зависимостей
pip install ".[dev]"

# Запуск тестов (SQLite, in-process)
pytest tests/ -v

# Запуск тестов в Docker
docker compose run --rm app sh -c "pip install '.[dev]' && pytest tests/ -v"
```

## Переменные окружения

| Переменная | По умолчанию | Описание |
|------------|-------------|----------|
| `APP_DATABASE_URL` | `postgresql://postgres:postgres@localhost:5432/approval_service` | URL базы данных |
| `APP_DEBUG` | `false` | Режим отладки |
| `APP_AUTH_USER_HEADER` | `X-User-Id` | Заголовок пользователя |
| `APP_AUTH_ROLES_HEADER` | `X-User-Roles` | Заголовок разрешений |

## Известные ограничения

- Нет пагинации в списке заявок
- Нет rate limiting
- Auth-заглушка, не JWT/OAuth2
- reviewerUserIds хранится как JSON-строка (нет many-to-many)
