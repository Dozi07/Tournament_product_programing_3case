# Архитектура backend

## Контур выполнения

FastAPI принимает набор файлов, проверяет формат и размер, вычисляет SHA-256, сохраняет оригиналы в persistent volume и создаёт `runs.status=queued`. Отдельный worker атомарно захватывает задачу через `FOR UPDATE SKIP LOCKED`. Импорт, нормализация, граф связей, сверки, витрина и автоматический отчёт публикуются одной транзакцией. До `completed` предметные методы возвращают HTTP 409.

```mermaid
flowchart LR
    UI[React или API-клиент] --> API[FastAPI]
    API --> FS[(Оригиналы файлов)]
    API --> PG[(PostgreSQL)]
    W[Worker] -->|SKIP LOCKED| PG
    W --> FS
    W --> ETL[CSV/XLSX и нормализация]
    ETL --> MAP[Детерминированные связи]
    MAP --> VIEW[Сделки, аномалии, отчёт]
    VIEW --> PG
```

Зависшая более десяти минут задача возвращается в очередь. Обработка выполняется идемпотентно внутри транзакции: незавершённые `source_rows`, связи и сделки не публикуются.

## Модель данных

```mermaid
erDiagram
    RUN ||--o{ SOURCE_FILE : contains
    SOURCE_FILE ||--o{ SOURCE_ROW : contains
    RUN ||--o{ DEAL : publishes
    DEAL ||--o{ DEAL_MEMBER : includes
    SOURCE_ROW ||--o| DEAL_MEMBER : maps
    SOURCE_ROW ||--o{ RECORD_LINK : child
    SOURCE_ROW ||--o{ RECORD_LINK : parent
    DEAL ||--o{ DEAL_CHECK : checks
    RUN ||--o{ ANOMALY : reports
    ANOMALY ||--o{ CORRECTION : history
    RUN ||--o{ QUALITY_SNAPSHOT : reports
```

PostgreSQL ограничивает одну активную подтверждённую связь на `(child_row_id, relation)` и одну активную принадлежность source row к сделке. Триггер запрещает изменение `raw`, `normalized`, координат источника и provenance. Ручные значения записываются отдельно в `source_rows.corrected`.

## Data Lineage

Основной путь направлен от ребёнка к родителю:

`FO2 → FO1`, `BO1/BO2 → FO2`, `portfolio → BO1`, `cashflow → BO2`.

`record_links` хранит правило, доказательства и решение `auto/manual`. `deal_members` связывает каждую подтверждённую исходную строку максимум с одной канонической сделкой. `v_lineage` выводит файл, лист, номер строки, родителя и правило. Корневая FO1-строка не имеет родителя.

## Агрегация

FO2, BO1, BO2, позиции и потоки агрегируются отдельно. После этого одна строка `deals` формирует одну строку `v_deal_matrix` на `(run_id, global_id)`. Позиции и потоки остаются в lineage и никогда не прибавляются к сумме сделки.

## Исправления

`set_parent`, `edit_fields` и `reject_candidate` выполняются с блокировкой запуска и проверкой `expected_revision`. Сервис сохраняет before/after, автора и причину, пересчитывает динамические сверки и текущий отчёт. Снимок `automatic` неизменяем. Дочерние строки следуют за переносимым BO по уже подтверждённым связям.
