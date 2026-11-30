import type { Anomaly, DealDetail, LineageRow, QualityReport, Run } from '../api/contracts'

export const MOCK_RUN_ID = '11111111-1111-4111-8111-111111111111'
export const MOCK_DEAL_ID = '22222222-2222-4222-8222-222222222222'
export const MOCK_ANOMALY_ID = '33333333-3333-4333-8333-333333333333'
const FILE_ID = '44444444-4444-4444-8444-444444444444'
const FO1_ROW = '55555555-5555-4555-8555-555555555551'
const FO2_ROW_A = '55555555-5555-4555-8555-555555555552'
const FO2_ROW_B = '55555555-5555-4555-8555-555555555553'
const BO2_ROW_A = '55555555-5555-4555-8555-555555555554'
const BO2_ROW_B = '55555555-5555-4555-8555-555555555555'

export const mockRun: Run = {
  id: MOCK_RUN_ID,
  status: 'completed',
  stage: 'published',
  created_at: '2026-11-30T08:15:00Z',
  finished_at: '2026-11-30T08:15:42Z',
  processing_ms: 42184,
  rules_version: 'demo-rules-1.4',
  revision: 3,
  files: [
    ['fo1', 'FO1-synthetic.csv', 48, 0], ['fo2', 'FO2-synthetic.csv', 63, 0],
    ['bo1', 'BO1-synthetic.csv', 31, 1], ['bo2', 'BO2-synthetic.csv', 28, 0],
    ['bo1_portfolio', 'BO1_portfolio-synthetic.csv', 76, 0], ['bo2_cashflows', 'BO2_cashflows-synthetic.csv', 84, 0],
  ].map(([dataset, filename, rows_read, rows_rejected], index) => ({ id: `aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa${index}`, dataset, filename, rows_read, rows_rejected })) as Run['files'],
  error: null,
}

export const mockLineage: LineageRow[] = [
  { row: { id: FO1_ROW, dataset: 'fo1', local_id: 'f1_demo_001', file_id: FILE_ID, filename: 'FO1-synthetic.csv', sheet: null, row_number: 12, raw: { global_id: 'GID-DEMO42', amount: '26327494.86', deal_type: 'STRUCT' }, normalized: { global_id: 'GID-demo42', amount: '26327494.86', deal_type: 'STRUCT' } }, parent_row_id: null, rule_code: 'fo1_root', decision: 'auto' },
  { row: { id: FO2_ROW_A, dataset: 'fo2', local_id: 'f2_demo_a', file_id: FILE_ID, filename: 'FO2-synthetic.csv', sheet: null, row_number: 19, raw: { fo1_deal_id: 'f1_demo_001', amount: '13163747.43', leg: 'BUY' }, normalized: { fo1_deal_id: 'f1_demo_001', amount: '13163747.43', leg: 'BUY' } }, parent_row_id: FO1_ROW, rule_code: 'fo2_to_fo1_local_id', decision: 'auto' },
  { row: { id: FO2_ROW_B, dataset: 'fo2', local_id: 'f2_demo_b', file_id: FILE_ID, filename: 'FO2-synthetic.csv', sheet: null, row_number: 20, raw: { fo1_deal_id: 'f1_demo_001', amount: '13163747.43', leg: 'SELL' }, normalized: { fo1_deal_id: 'f1_demo_001', amount: '13163747.43', leg: 'SELL' } }, parent_row_id: FO1_ROW, rule_code: 'fo2_to_fo1_local_id', decision: 'auto' },
  { row: { id: BO2_ROW_A, dataset: 'bo2', local_id: 'b2_demo_a', file_id: FILE_ID, filename: 'BO2-synthetic.csv', sheet: null, row_number: 7, raw: { fo2_deal_id: 'f2_demo_a', global_id: '', volume_amount: '13163747.43' }, normalized: { fo2_deal_id: 'f2_demo_a', global_id: 'GID-demo42', volume_amount: '13163747.43' } }, parent_row_id: FO2_ROW_A, rule_code: 'bo2_to_fo2_direct', decision: 'auto' },
  { row: { id: BO2_ROW_B, dataset: 'bo2', local_id: 'b2_demo_b', file_id: FILE_ID, filename: 'BO2-synthetic.csv', sheet: null, row_number: 8, raw: { fo2_deal_id: 'f2_demo_b', global_id: 'GID-WRONG', volume_amount: '13163747.43' }, normalized: { fo2_deal_id: 'f2_demo_b', global_id: 'GID-demo42', volume_amount: '13163747.43' } }, parent_row_id: FO2_ROW_B, rule_code: 'bo2_to_fo2_direct', decision: 'manual' },
]

const baseSystems: DealDetail['systems'] = {
  fo1: { status: 'present', component_count: 1, expected_count: 1, amount: '26327494.86', currency: 'CNY' },
  fo2: { status: 'present', component_count: 2, expected_count: 2, amount: '26327494.86', currency: 'CNY' },
  bo1: { status: 'not_applicable', component_count: 0, expected_count: null, amount: null, currency: null },
  bo2: { status: 'present', component_count: 2, expected_count: 2, amount: '26327494.86', currency: 'CNY' },
}

export const mockDeal: DealDetail = {
  id: MOCK_DEAL_ID,
  global_id: 'GID-demo42',
  deal_no: 'D001042',
  product_type: 'STRUCT',
  currency: 'CNY',
  canonical_amount: '26327494.8600',
  route_status: 'complete',
  amount_check_status: 'pass',
  systems: baseSystems,
  open_anomaly_count: 1,
  attributes: { trade_date: '2026-10-14', maturity_date: '2028-10-14', counterparty_inn: '7700000001' },
  members: mockLineage,
  checks: [{ rule_code: 'fo1_vs_fo2_sum', status: 'pass', delta: '0.00', tolerance: '0.01', currency: 'CNY' }, { rule_code: 'fo2_vs_bo2_component', status: 'pass', delta: '0.00', tolerance: '0.00', currency: 'CNY' }],
  anomaly_ids: [MOCK_ANOMALY_ID],
}

export const mockAnomaly: Anomaly = {
  id: MOCK_ANOMALY_ID,
  code: 'conflicting_global_id',
  severity: 'error',
  status: 'open',
  message: 'Global ID в BO2 противоречит подтверждённой компонентной связи',
  row_ids: [BO2_ROW_B],
  deal_id: MOCK_DEAL_ID,
  details: { source_global_id: 'GID-WRONG', inherited_global_id: 'GID-demo42', relation: 'bo2_to_fo2_direct' },
  candidates: [{ row_id: FO2_ROW_B, deal_id: MOCK_DEAL_ID, rule_code: 'same_fo2_reference', matching_fields: ['fo2_deal_id', 'amount', 'leg'], conflicting_fields: ['global_id'] }],
  history: [],
}

const metrics = {
  linked_trade_rows: { numerator: 168, denominator: 170, rate: 0.988235 },
  route_complete_deals: { numerator: 46, denominator: 48, rate: 0.958333 },
  strict_raw_one_to_one_deals: { numerator: 31, denominator: 48, rate: 0.645833 },
  strict_raw_one_to_one_rows: { numerator: 93, denominator: 170, rate: 0.547059 },
  raw_split_deals: 17, consolidated_split_deals: 15, unresolved_split_deals: 2, open_anomalies: 4, affected_rows: 6,
}

export const mockReport: QualityReport = {
  run_id: MOCK_RUN_ID,
  revision: 3,
  rules_version: 'demo-rules-1.4',
  processing_ms: 42184,
  input_rows_by_dataset: { fo1: 48, fo2: 63, bo1: 31, bo2: 28, bo1_portfolio: 76, bo2_cashflows: 84 },
  automatic: metrics,
  current: { ...metrics, route_complete_deals: { numerator: 47, denominator: 48, rate: 0.979167 }, unresolved_split_deals: 1, open_anomalies: 3, affected_rows: 4 },
  open_anomalies_by_code: { missing_back_office: 2, conflicting_global_id: 1 },
  missing_fields_by_dataset: { bo1: { currency: 3 }, fo1: { currency: 1 }, bo2: { counterparty_inn: 2 } },
  amount_checks_by_status: { pass: 45, fail: 1, not_checkable: 2 },
}
