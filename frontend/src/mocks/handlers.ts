import { delay, http, HttpResponse } from 'msw'
import type { CorrectionCommand } from '../api/contracts'
import { MOCK_ANOMALY_ID, MOCK_DEAL_ID, MOCK_RUN_ID, mockAnomaly, mockDeal, mockLineage, mockReport, mockRun } from './data'

const list = <T,>(items: T[], revision = 3) => ({ items, total: items.length, limit: 50, offset: 0, revision })

export const handlers = [
  http.get('/api/v1/runs', () => HttpResponse.json({ items: [mockRun], total: 1, limit: 10, offset: 0 })),
  http.post('/api/v1/runs', async () => { await delay(250); return HttpResponse.json(mockRun, { status: 202 }) }),
  http.get('/api/v1/runs/:runId', () => HttpResponse.json(mockRun)),
  http.get('/api/v1/runs/:runId/deals', () => HttpResponse.json(list([mockDeal]))),
  http.get('/api/v1/runs/:runId/deals/:dealId', () => HttpResponse.json(mockDeal)),
  http.get('/api/v1/runs/:runId/deals/:dealId/lineage', () => HttpResponse.json(list(mockLineage))),
  http.get('/api/v1/runs/:runId/rows/:rowId', ({ params }) => {
    const item = mockLineage.find((row) => row.row.id === params.rowId)
    return item ? HttpResponse.json(item.row) : HttpResponse.json({ error: { code: 'not_found', message: 'Строка не найдена', details: {}, request_id: 'mock-request' } }, { status: 404 })
  }),
  http.get('/api/v1/runs/:runId/anomalies', () => HttpResponse.json(list([mockAnomaly]))),
  http.get('/api/v1/runs/:runId/anomalies/:anomalyId', () => HttpResponse.json(mockAnomaly)),
  http.post('/api/v1/runs/:runId/anomalies/:anomalyId/corrections', async ({ request }) => {
    const command = await request.json() as CorrectionCommand
    return HttpResponse.json({ correction: { id: '99999999-9999-4999-8999-999999999999', action: command.action, reason: command.reason, actor: 'synthetic.operator', created_at: '2026-11-30T09:00:00Z', before: {}, after: command }, anomaly: { ...mockAnomaly, status: command.action === 'reject_candidate' ? 'open' : 'resolved' }, affected_deal_ids: [MOCK_DEAL_ID], revision: 4 }, { status: 201 })
  }),
  http.get('/api/v1/runs/:runId/report', () => HttpResponse.json(mockReport)),
  http.get('/api/v1/runs/:runId/exports/matrix.csv', () => new HttpResponse('global_id,route_status\nGID-demo42,complete\n', { headers: { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="matrix-synthetic.csv"' } })),
  http.get('/api/v1/health', () => HttpResponse.json({ status: 'ok', database: 'available' })),
]

export { MOCK_ANOMALY_ID, MOCK_DEAL_ID, MOCK_RUN_ID }
