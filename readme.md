# TravelerAPI - реалізація (Python / FastAPI / PostgreSQL)

## Швидкий старт

```bash
# варіант 1: Docker (API + PostgreSQL)
cp .env.example .env          # задати пароль БД та інші параметри
docker compose up --build
curl http://localhost:4567/health

# варіант 2: локально (PostgreSQL вже запущено, база traveler створена)
pip install -r requirements.txt
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/traveler
uvicorn app.main:app --host 127.0.0.1 --port 4567 --workers 4
```

Схема БД створюється автоматично під час першого запуску (`db/schema.sql`).

## Docker

| Файл | Призначення |
|---|---|
| `Dockerfile` | багатоетапна збірка (builder з venv -> runtime), процес від користувача `app`, HEALTHCHECK на `/health` |
| `docker-compose.yml` | сервіси `db` (PostgreSQL 16) і `api`, іменований том `pgdata`, healthcheck, обмеження CPU/пам'яті, окрема мережа |
| `docker-compose.dev.yml` | режим розроблення: код монтується в контейнер, `uvicorn --reload` |
| `.env.example` | усі змінні оточення з прикладами; скопіювати в `.env` (його немає в git) |
| `.dockerignore` | що не потрапляє в образ (тести, документація, `.git`, `.env`) |

```bash
docker compose ps
docker compose logs -f api
docker stats
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build   # dev-режим
```

## Тести

```bash
hurl --test tests/ --variables-file tests/variables.properties   # функціональні (hurl)
python tests/concurrency/concurrency_test.py                     # паралельні (race conditions)
```

## Структура

| Шлях | Що там |
|---|---|
| `app/main.py` | FastAPI-застосунок: маршрути, обробка помилок -> HTTP-коди |
| `app/schemas.py` | Pydantic-моделі запитів (валідація) |
| `app/repository.py` | SQL-запити, optimistic/pessimistic locking |
| `app/db.py` | пул з'єднань psycopg, ініціалізація схеми |
| `db/schema.sql` | робоча схема БД |
| `db/migrations/` | міграції поверх початкової схеми |
| `docs/` | OpenAPI (Swagger) документація та вихідна схема БД |
| `tests/*.hurl` | hurl-тести |
| `tests/concurrency/` | паралельні тести проблем 1-3 |

## Optimistic locking локацій

Після базової реалізації локації також отримали колонку `version`
(міграція `db/migrations/002_location_version.sql`). `PUT /api/locations/{id}` тепер
вимагає поле `version`; застаріла версія повертає `409 Conflict` з `current_version`.

## Тестування продуктивності (k6)

Сценарії k6 лежать у `tests/performance-tests` (на основі шаблону
[SumDU.DDS.25F.lab2](https://github.com/potapuff/SumDU.DDS.25F.lab2)).
Baseline (лаб. 2) знято з API і PostgreSQL, запущеними локально без Docker; ті самі сценарії запускаються і проти контейнерів (`docker compose up`).

```bash
cd tests/performance-tests
k6 run tests/smoke-test.js          # або ./run.sh smoke-test (HTML-звіт у reports/)
```

Адаптації шаблону під цей проєкт:
- `PUT /api/locations/{id}` вимагає `version` (optimistic locking з лаб. 1),
  тож `updateLocation()` і сценарії передають версію локації та обробляють 409;
- суми округлюються до 2 знаків (`roundMoney`), бо API приймає `NUMERIC(10,2)`;
- `randomIntBetween`/`randomItem` реалізовані локально замість jslib.k6.io.

---

# Завдання (оригінальний опис)

# System Overview



Build a Travel Planner REST API with PostgreSQL that handles concurrent editing of travel plans. Focus on ACID transactions and optimistic locking to prevent data conflicts.



## Core Entities

```

typescriptTravelPlan {
  id: UUID
  title: string
  description?: string
  start_date?: date
  end_date?: date
  budget?: decimal
  currency: string = 'USD'
  is_public: boolean = false
  version: integer = 1  // Optimistic locking
  created_at: timestamp
  updated_at: timestamp
}


Location {
  id: UUID
  travel_plan_id: UUID (FK)
  name: string
  address?: string
  latitude?: decimal
  longitude?: decimal
  visit_order: integer     // Auto-increment on insert
  arrival_date?: timestamp
  departure_date?: timestamp
  budget?: decimal
  notes?: text
  created_at: timestamp
}

```

## Critical API Endpoints

```

# Travel Plans
GET    /api/travel-plans                 # List with pagination
POST   /api/travel-plans                 # Create new plan
GET    /api/travel-plans/{id}            # Get plan with locations
PUT    /api/travel-plans/{id}            # Update with version check
DELETE /api/travel-plans/{id}            # Cascade delete

# Locations (always scoped to plan)
POST   /api/travel-plans/{id}/locations     # Add location (auto-order)
PUT    /api/locations/{id}                 # Update single location
DELETE /api/locations/{id}                 # Delete location

```

## Concurrency Patterns to Implement

* Optimistic Locking for travel\_plans using version field
* Auto-incrementing visit\_order for new locations
* Transaction Isolation for location updates
* Cascade Operations with proper foreign key constraints

## Database Design Requirements

* Use UUIDs for all primary keys
* Auto-assign visit\_order = MAX(visit\_order) + 1 for new locations
* Add proper indexes for query performance
* Implement check constraints for data validity
* Create triggers for auto-updating timestamp fields
* Foreign key constraints with CASCADE deletes

## Success Criteria
* Handle concurrent edits without lost updates
* Location addition works with auto-ordering
* Location updates are atomic and consistent
* All operations complete in <200ms
* Comprehensive test coverage with race condition scenarios



# Testing

```cmd

   hurl --test .\tests\ --variables-file .\tests\variables.properties
```

