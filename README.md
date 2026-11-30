# Сквозной идентификатор сделок

Локальное приложение для импорта FO1/FO2/BO1/BO2, просмотра матрицы Global ID и происхождения связей, разбора аномалий, ручных исправлений и выгрузки CSV.

## Быстрый запуск

Требуются Docker и Docker Compose.

```bash
docker compose up --build
```

После старта:

- Интерфейс: `http://localhost:8000/`
- Swagger: `http://localhost:8000/docs`
- OpenAPI: `http://localhost:8000/openapi.json`
- healthcheck: `http://localhost:8000/health` и `http://localhost:8000/api/v1/health`
- PostgreSQL: сервис `db`, база `reconciliation`

Compose собирает React и включает его в образ FastAPI. Для первого импорта можно выбрать четыре основные выгрузки из `fixtures/` и при желании добавить `BO1_portfolio.csv` и `BO2_cashflows.csv`. Чтобы переопределить настройки, скопируйте `.env.example` в `.env` и отредактируйте значения.

Оригиналы загруженных файлов и PostgreSQL сохраняются в именованных volumes. `docker compose down` не удаляет данные; удаление volumes выполняется только явной командой пользователя.

## Импорт

```bash
curl -i -X POST http://localhost:8000/api/v1/runs \
  -H 'Idempotency-Key: demo-2026-11-30' \
  -F 'fo1=@FO1.xlsx' \
  -F 'fo2=@FO2.xlsx' \
  -F 'bo1=@BO1.xlsx' \
  -F 'bo2=@BO2.xlsx' \
  -F 'bo1_portfolio=@BO1_portfolio.xlsx' \
  -F 'bo2_cashflows=@BO2_cashflows.xlsx'
```

Ответ 202 содержит Run и заголовок `Location`. Worker обрабатывает задачу из PostgreSQL. До `completed` витрина, аномалии и отчёт возвращают 409. Повтор с тем же ключом и тем же содержимым возвращает исходный run; другой набор с тем же ключом — 409.

## Команды разработки

Локально нужен Python 3.11+.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e './backend[dev]'
cd backend
../.venv/bin/pytest
../.venv/bin/ruff check app tests
../.venv/bin/python -m compileall -q app tests
DATABASE_URL='postgresql+psycopg://reconciliation:reconciliation@localhost:5432/reconciliation' ../.venv/bin/alembic upgrade head
PYTHONPATH=. ../.venv/bin/python scripts/export_openapi.py
```

Полная контрольная обработка приложенных файлов без их копирования в репозиторий:

```bash
cd backend
PYTHONPATH=. ../.venv/bin/python scripts/acceptance_full.py '/путь/к/каталогу/с/XLSX'
```

## Проверка через SQL

```bash
psql "$DATABASE_URL" -v run_id='<UUID запуска>' -f sql/checks.sql
```

Обязательные представления:

- `v_deal_matrix` — одна строка на `(run_id, global_id)`;
- `v_lineage` — исходный файл, лист, строка, родитель и правило;
- `v_quality_report` — automatic/current с определениями, числителями и знаменателями.

## Миграции

Compose запускает отдельный одноразовый сервис `migrate`, затем API и worker. Ручные команды:

```bash
cd backend
alembic upgrade head
alembic downgrade base
```

## Frontend

В разработке Vite проксирует `/api` на `http://127.0.0.1:8000`. Команды разработки и проверки интерфейса описаны в [frontend/README.md](frontend/README.md).

## Документы

- `docs/architecture.md` — ER, очередь и Data Lineage;
- `docs/data-profile.md` — поля, ключи, хэши и качество;
- `docs/acceptance.md` — фактические счётчики, тесты и ограничения;
- `docs/decisions.md` — технические допущения;
- `docs/openapi.json` — автоматически сгенерированный контракт;
- `sql/checks.sql` — воспроизводимые инварианты.
