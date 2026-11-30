import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { queryKeys } from '../../api/queries'
import { mockAnomaly, MOCK_RUN_ID } from '../../mocks/data'
import { server } from '../../test/server'
import { CorrectionPanel } from './CorrectionPanel'

function renderPanel(client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })) {
  render(<QueryClientProvider client={client}><CorrectionPanel runId={MOCK_RUN_ID} anomaly={mockAnomaly} revision={3} onConflictRefresh={vi.fn()} /></QueryClientProvider>)
  return client
}

async function submitCorrection() {
  const user = userEvent.setup()
  await user.type(screen.getByRole('textbox', { name: /Причина решения/i }), 'Проверена исходная ссылка')
  await user.click(screen.getByRole('button', { name: 'Проверить и подтвердить' }))
  await user.click(screen.getByRole('button', { name: 'Подтвердить' }))
}

describe('CorrectionPanel', () => {
  it('показывает конфликт ревизии и не повторяет команду автоматически', async () => {
    let calls = 0
    server.use(http.post('/api/v1/runs/:runId/anomalies/:anomalyId/corrections', () => {
      calls += 1
      return HttpResponse.json({ error: { code: 'stale_revision', message: 'Ревизия устарела', details: {}, request_id: 'req-409' } }, { status: 409 })
    }))
    renderPanel()
    await submitCorrection()
    expect(await screen.findByText('Данные изменились')).toBeVisible()
    expect(screen.getByRole('button', { name: /обновить данные/i })).toBeVisible()
    expect(calls).toBe(1)
  })

  it('после подтверждённого 201 инвалидирует связанные query', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
    client.setQueryData(queryKeys.run(MOCK_RUN_ID), { revision: 3 })
    client.setQueryData(queryKeys.report(MOCK_RUN_ID), { revision: 3 })
    renderPanel(client)
    await submitCorrection()
    expect(await screen.findByText(/Новая ревизия:/)).toBeVisible()
    await waitFor(() => expect(client.getQueryState(queryKeys.run(MOCK_RUN_ID))?.isInvalidated).toBe(true))
    expect(client.getQueryState(queryKeys.report(MOCK_RUN_ID))?.isInvalidated).toBe(true)
  })
})
