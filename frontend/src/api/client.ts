import type {
  AnomaliesFilters,
  Anomaly,
  CorrectionCommand,
  CorrectionResult,
  DealDetail,
  DealsFilters,
  DealSummary,
  LineageRow,
  ListResponse,
  QualityReport,
  Run,
  RunsFilters,
  RunsResponse,
  SourceRow,
  UploadFiles,
} from './contracts'
import { ApiError, toApiError } from './errors'

const API_BASE = '/api/v1'

function queryString<T extends object>(values: T): string {
  const params = new URLSearchParams()
  Object.entries(values as Record<string, string | number | undefined>).forEach(([key, value]) => {
    if (value !== undefined && value !== '') params.set(key, String(value))
  })
  const result = params.toString()
  return result ? `?${result}` : ''
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        Accept: 'application/json',
        ...init?.headers,
      },
    })
  } catch (error) {
    throw new ApiError(error instanceof Error ? error.message : 'Не удалось связаться с API.', 0, 'network_error')
  }
  if (!response.ok) throw await toApiError(response)
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  createRun(files: UploadFiles, idempotencyKey = crypto.randomUUID()) {
    const form = new FormData()
    Object.entries(files).forEach(([dataset, file]) => {
      if (file) form.append(dataset, file)
    })
    return request<Run>('/runs', {
      method: 'POST',
      headers: { 'Idempotency-Key': idempotencyKey },
      body: form,
    })
  },
  getRuns(filters: RunsFilters = {}) {
    return request<RunsResponse>(`/runs${queryString(filters)}`)
  },
  getRun(runId: string) {
    return request<Run>(`/runs/${encodeURIComponent(runId)}`)
  },
  getDeals(runId: string, filters: DealsFilters = {}) {
    return request<ListResponse<DealSummary>>(`/runs/${encodeURIComponent(runId)}/deals${queryString(filters)}`)
  },
  getDeal(runId: string, dealId: string) {
    return request<DealDetail>(`/runs/${encodeURIComponent(runId)}/deals/${encodeURIComponent(dealId)}`)
  },
  getLineage(runId: string, dealId: string, limit = 200, offset = 0, dataset = '') {
    return request<ListResponse<LineageRow>>(
      `/runs/${encodeURIComponent(runId)}/deals/${encodeURIComponent(dealId)}/lineage${queryString({ limit, offset, dataset })}`,
    )
  },
  getSourceRow(runId: string, rowId: string) {
    return request<SourceRow>(`/runs/${encodeURIComponent(runId)}/rows/${encodeURIComponent(rowId)}`)
  },
  getAnomalies(runId: string, filters: AnomaliesFilters = {}) {
    return request<ListResponse<Anomaly>>(`/runs/${encodeURIComponent(runId)}/anomalies${queryString(filters)}`)
  },
  getAnomaly(runId: string, anomalyId: string) {
    return request<Anomaly>(`/runs/${encodeURIComponent(runId)}/anomalies/${encodeURIComponent(anomalyId)}`)
  },
  correctAnomaly(runId: string, anomalyId: string, command: CorrectionCommand) {
    return request<CorrectionResult>(
      `/runs/${encodeURIComponent(runId)}/anomalies/${encodeURIComponent(anomalyId)}/corrections`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(command),
      },
    )
  },
  getReport(runId: string) {
    return request<QualityReport>(`/runs/${encodeURIComponent(runId)}/report`)
  },
  async downloadMatrix(runId: string): Promise<void> {
    let response: Response
    try {
      response = await fetch(`${API_BASE}/runs/${encodeURIComponent(runId)}/exports/matrix.csv`, {
        headers: { Accept: 'text/csv' },
      })
    } catch (error) {
      throw new ApiError(error instanceof Error ? error.message : 'Не удалось скачать CSV.', 0, 'network_error')
    }
    if (!response.ok) throw await toApiError(response)
    const blob = await response.blob()
    if (!blob.size) throw new ApiError('Сервер вернул пустой файл.', 500, 'empty_export')
    const disposition = response.headers.get('Content-Disposition')
    const encodedName = disposition?.match(/filename\*=UTF-8''([^;]+)/i)?.[1]
    const plainName = disposition?.match(/filename=(?:"([^"]+)"|([^;]+))/i)
    let filename = plainName?.[1] || plainName?.[2]?.trim() || `matrix-${runId}.csv`
    if (encodedName) {
      try {
        filename = decodeURIComponent(encodedName.trim())
      } catch {
        // Keep the plain name when the encoded header is malformed.
      }
    }
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = filename
    document.body.append(anchor)
    anchor.click()
    anchor.remove()
    URL.revokeObjectURL(url)
  },
}
