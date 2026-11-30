export type UUID = string
export type DecimalString = string
export type JsonObject = Record<string, unknown>

export type Dataset = 'fo1' | 'fo2' | 'bo1' | 'bo2' | 'bo1_portfolio' | 'bo2_cashflows'
export type RunStatus = 'queued' | 'processing' | 'completed' | 'failed'
export type RouteStatus = 'complete' | 'incomplete' | 'unknown' | 'conflict'
export type AmountCheckStatus = 'pass' | 'fail' | 'not_checkable'
export type SystemPresence = 'present' | 'missing' | 'partial' | 'not_applicable' | 'unknown'

export interface ApiErrorBody {
  code: string
  message: string
  details: JsonObject
  request_id: string
}

export interface FileSummary {
  id: UUID
  dataset: Dataset
  filename: string
  rows_read: number | null
  rows_rejected: number | null
}

export interface Run {
  id: UUID
  status: RunStatus
  stage: string | null
  created_at: string
  finished_at: string | null
  processing_ms: number | null
  rules_version: string
  revision: number
  files: FileSummary[]
  error: ApiErrorBody | null
}

export interface SystemStatus {
  status: SystemPresence
  component_count: number
  expected_count: number | null
  amount: DecimalString | null
  currency: string | null
}

export type CoreSystem = 'fo1' | 'fo2' | 'bo1' | 'bo2'

export interface DealSummary {
  id: UUID
  global_id: string
  deal_no: string | null
  product_type: string | null
  currency: string | null
  canonical_amount: DecimalString | null
  route_status: RouteStatus
  amount_check_status: AmountCheckStatus
  systems: Record<CoreSystem, SystemStatus>
  open_anomaly_count: number
}

export interface SourceRow {
  id: UUID
  dataset: string
  local_id: string | null
  file_id: UUID
  filename: string
  sheet: string | null
  row_number: number
  raw: JsonObject
  normalized: JsonObject
}

export interface LineageRow {
  row: SourceRow
  parent_row_id: UUID | null
  rule_code: string
  decision: 'auto' | 'manual'
}

export interface Check {
  rule_code: string
  status: string
  delta: DecimalString | null
  tolerance: DecimalString | null
  currency: string | null
}

export interface DealDetail extends DealSummary {
  attributes: JsonObject
  members: LineageRow[]
  checks: Check[]
  anomaly_ids: UUID[]
}

export interface Candidate {
  row_id: UUID
  deal_id: UUID | null
  rule_code: string
  matching_fields: string[]
  conflicting_fields: string[]
}

export interface CorrectionEvent {
  id: UUID
  action: string
  reason: string
  actor: string
  created_at: string
  before: JsonObject
  after: JsonObject
}

export interface Anomaly {
  id: UUID
  code: string
  severity: 'warning' | 'error'
  status: 'open' | 'resolved'
  message: string
  row_ids: UUID[]
  deal_id: UUID | null
  details: JsonObject
  candidates?: Candidate[]
  history?: CorrectionEvent[]
}

export type CorrectionCommand =
  | { action: 'set_parent'; source_row_id: UUID; parent_row_id: UUID; expected_revision: number; reason: string }
  | { action: 'edit_fields'; source_row_id: UUID; fields: Record<string, string>; expected_revision: number; reason: string }
  | { action: 'reject_candidate'; source_row_id: UUID; candidate_row_id: UUID; expected_revision: number; reason: string }

export interface CorrectionResult {
  correction: CorrectionEvent
  anomaly: Anomaly
  affected_deal_ids: UUID[]
  revision: number
}

export interface CountRatio {
  numerator: number
  denominator: number
  rate: number | null
}

export interface Metrics {
  linked_trade_rows: CountRatio
  route_complete_deals: CountRatio
  strict_raw_one_to_one_deals: CountRatio
  strict_raw_one_to_one_rows: CountRatio
  raw_split_deals: number
  consolidated_split_deals: number
  unresolved_split_deals: number
  open_anomalies: number
  affected_rows: number
}

export interface QualityReport {
  run_id: UUID
  revision: number
  rules_version: string
  processing_ms: number
  input_rows_by_dataset: Record<string, number>
  automatic: Metrics
  current: Metrics
  open_anomalies_by_code: Record<string, number>
  missing_fields_by_dataset: Record<string, Record<string, number>>
  amount_checks_by_status: Record<string, number>
}

export interface ListResponse<T> {
  items: T[]
  total: number
  limit: number
  offset: number
  revision: number
}

export type RunsResponse = Omit<ListResponse<Run>, 'revision'>

export interface RunsFilters { limit?: number; offset?: number; status?: RunStatus | '' }
export interface DealsFilters {
  limit?: number
  offset?: number
  q?: string
  product_type?: string
  route_status?: RouteStatus | ''
  amount_check_status?: AmountCheckStatus | ''
}
export interface AnomaliesFilters {
  limit?: number
  offset?: number
  status?: 'open' | 'resolved' | ''
  code?: string
  severity?: 'warning' | 'error' | ''
  source?: string
}

export type UploadFiles = Record<'fo1' | 'fo2' | 'bo1' | 'bo2', File> &
  Partial<Record<'bo1_portfolio' | 'bo2_cashflows', File>>
