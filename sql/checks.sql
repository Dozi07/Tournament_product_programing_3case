-- Запуск: psql "$DATABASE_URL" -v run_id='<UUID>' -f sql/checks.sql
-- Каждый запрос должен вернуть ноль нарушений либо одинаковые контрольные значения.

\set ON_ERROR_STOP on

SELECT 'duplicate_deal_global_id' AS check_name, count(*) AS violations
FROM (
  SELECT run_id, global_id
  FROM deals
  WHERE run_id = :'run_id'::uuid
  GROUP BY run_id, global_id
  HAVING count(*) > 1
) q;

SELECT 'deal_matrix_not_one_row_per_global_id' AS check_name, count(*) AS violations
FROM (
  SELECT run_id, global_id
  FROM v_deal_matrix
  WHERE run_id = :'run_id'::uuid
  GROUP BY run_id, global_id
  HAVING count(*) <> 1
) q;

SELECT 'multiple_active_confirmed_parents' AS check_name, count(*) AS violations
FROM (
  SELECT child_row_id, relation
  FROM record_links
  WHERE run_id = :'run_id'::uuid AND active AND status = 'confirmed'
  GROUP BY child_row_id, relation
  HAVING count(*) > 1
) q;

SELECT 'multiple_active_deal_memberships' AS check_name, count(*) AS violations
FROM (
  SELECT source_row_id
  FROM deal_members
  WHERE run_id = :'run_id'::uuid AND active
  GROUP BY source_row_id
  HAVING count(*) > 1
) q;

SELECT 'cross_run_record_links' AS check_name, count(*) AS violations
FROM record_links rl
JOIN source_rows child ON child.id = rl.child_row_id
JOIN source_rows parent ON parent.id = rl.parent_row_id
WHERE rl.run_id = :'run_id'::uuid
  AND (child.run_id <> rl.run_id OR parent.run_id <> rl.run_id);

SELECT 'cross_run_deal_memberships' AS check_name, count(*) AS violations
FROM deal_members dm
JOIN source_rows sr ON sr.id = dm.source_row_id
JOIN deals d ON d.id = dm.deal_id
WHERE dm.run_id = :'run_id'::uuid
  AND (sr.run_id <> dm.run_id OR d.run_id <> dm.run_id);

SELECT 'matrix_count_differs_from_deals' AS check_name,
       abs((SELECT count(*) FROM deals WHERE run_id = :'run_id'::uuid)
         - (SELECT count(*) FROM v_deal_matrix WHERE run_id = :'run_id'::uuid)) AS violations;

SELECT 'lineage_missing_source_coordinates' AS check_name, count(*) AS violations
FROM v_lineage
WHERE run_id = :'run_id'::uuid
  AND (source_file IS NULL OR row_number IS NULL);

SELECT 'child_rows_changed_trade_amount' AS check_name, count(*) AS violations
FROM v_deal_matrix m
WHERE m.run_id = :'run_id'::uuid
  AND (
    SELECT count(*)
    FROM v_lineage l
    WHERE l.deal_id = m.deal_id AND l.dataset IN ('bo1_portfolio', 'bo2_cashflows')
  ) > 0
  AND m.canonical_amount IS DISTINCT FROM (
    SELECT COALESCE(sr.corrected ->> 'amount', sr.normalized ->> 'amount')::numeric
    FROM deal_members dm
    JOIN source_rows sr ON sr.id = dm.source_row_id
    WHERE dm.deal_id = m.deal_id AND dm.active AND sr.dataset = 'fo1'
    ORDER BY sr.id
    LIMIT 1
  );

SELECT 'automatic_snapshot_count' AS check_name,
       abs(1 - count(*)) AS violations
FROM quality_snapshots
WHERE run_id = :'run_id'::uuid AND snapshot_kind = 'automatic';

SELECT 'current_snapshot_count' AS check_name,
       abs(1 - count(*)) AS violations
FROM quality_snapshots
WHERE run_id = :'run_id'::uuid AND snapshot_kind = 'current';

-- Сопоставление сохранённых числителей с фактическими таблицами.
WITH current_report AS (
  SELECT metrics
  FROM quality_snapshots
  WHERE run_id = :'run_id'::uuid AND snapshot_kind = 'current'
), actual AS (
  SELECT count(*) FILTER (WHERE route_status = 'complete') AS route_complete,
         count(*) AS deals
  FROM deals
  WHERE run_id = :'run_id'::uuid
)
SELECT 'quality_report_route_complete_mismatch' AS check_name,
       CASE WHEN
         (current_report.metrics -> 'route_complete_deals' ->> 'numerator')::integer = actual.route_complete
         AND (current_report.metrics -> 'route_complete_deals' ->> 'denominator')::integer = actual.deals
       THEN 0 ELSE 1 END AS violations
FROM current_report CROSS JOIN actual;

-- Контрольные счётчики выбранного запуска.
SELECT dataset, count(*) AS rows
FROM source_rows
WHERE run_id = :'run_id'::uuid
GROUP BY dataset
ORDER BY dataset;

SELECT snapshot_kind,
       metrics -> 'linked_trade_rows' AS linked_trade_rows,
       metrics -> 'route_complete_deals' AS route_complete_deals,
       metrics -> 'strict_raw_one_to_one_deals' AS strict_raw_one_to_one_deals,
       metrics -> 'strict_raw_one_to_one_rows' AS strict_raw_one_to_one_rows
FROM quality_snapshots
WHERE run_id = :'run_id'::uuid
ORDER BY snapshot_kind;
