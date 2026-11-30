# Контур сделок — frontend

Русскоязычный React-интерфейс для импорта банковских выгрузок, просмотра матрицы Global ID, Data Lineage, разбора аномалий, ручных корректировок и сравнения отчётов качества.

## Запуск

Для запуска всего приложения из корня репозитория используйте `docker compose up --build` и откройте `http://localhost:8000/`. Для отдельной разработки frontend потребуется Node.js 24 и pnpm.

```bash
cd frontend
pnpm install
pnpm dev
```

По умолчанию Vite слушает `http://localhost:4173` и проксирует `/api` на `http://127.0.0.1:8000`. Другой адрес backend задаётся так:

```bash
VITE_API_PROXY_TARGET=http://127.0.0.1:9000 pnpm dev
```

Production-сборка вызывает только относительные URL `/api/v1/...`:

```bash
pnpm build
```

Готовые файлы находятся в `dist/` и должны раздаваться на одном origin с FastAPI либо через reverse proxy, маршрутизирующий `/api` на backend.

## Проверки

```bash
pnpm typecheck
pnpm lint
pnpm test:run
pnpm build
pnpm e2e
```

По умолчанию Playwright использует синтетические ответы MSW. Для проверки настоящего API поднимите Compose и запустите сценарий с контрольными выгрузками из `fixtures/`. В PowerShell:

```powershell
$env:PLAYWRIGHT_LIVE='true'
$env:PLAYWRIGHT_CHANNEL='chrome'
pnpm.cmd e2e
```

Без `PLAYWRIGHT_CHANNEL` используется Chromium, установленный командой `pnpm exec playwright install chromium`. Сценарий создаёт тестовый запуск в локальной базе.

## Режим разработки без backend

Синтетический dev-режим включается только явно:

```bash
VITE_ENABLE_MOCKS=true pnpm dev
```

В Windows PowerShell:

```powershell
$env:VITE_ENABLE_MOCKS='true'; pnpm.cmd dev
```

MSW-файлы помечены как синтетические и не подключаются в production (`import.meta.env.DEV`). При обычном запуске ошибки сети отображаются пользователю; silent fallback на mock отсутствует.

## API-контракт

Клиент реализует endpoints спецификации `/api/v1`: runs, deals, lineage, rows, anomalies/corrections, report и CSV export. Суммы сохраняются как `decimal-string`; форматтер не преобразует их в JavaScript `Number`. После успешной правки инвалидируются run, deals, deal detail, lineage, anomalies и report. При `409` команда автоматически не повторяется.

Типы в `src/api/contracts.ts` поддерживаются вручную. Схема backend находится в `docs/openapi.json`.
