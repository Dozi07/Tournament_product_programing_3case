import { expect, test } from '@playwright/test'
import { MOCK_ANOMALY_ID, MOCK_DEAL_ID, MOCK_RUN_ID } from '../src/mocks/data'

test('синтетический MSW-сценарий: матрица → lineage → правка → отчёт', async ({ page }) => {
  await page.goto(`/runs/${MOCK_RUN_ID}/deals`)
  await expect(page.getByRole('heading', { name: 'Матрица сделок' })).toBeVisible()
  await expect(page.getByText('GID-demo42')).toBeVisible()

  await page.goto(`/runs/${MOCK_RUN_ID}/deals/${MOCK_DEAL_ID}`)
  await expect(page.getByRole('heading', { name: 'GID-demo42' })).toBeVisible()
  await page.getByRole('tab', { name: 'Data Lineage' }).click()
  await expect(page.locator('summary strong').getByText('f1_demo_001', { exact: true })).toBeVisible()

  await page.goto(`/runs/${MOCK_RUN_ID}/anomalies/${MOCK_ANOMALY_ID}`)
  await page.getByLabel('Причина решения').fill('Проверено по исходной выгрузке')
  await page.getByRole('button', { name: 'Проверить и подтвердить' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Подтвердить', exact: true }).click()
  await expect(page.getByText(/Сервер подтвердил правку/)).toContainText('Новая ревизия: 4')

  await page.goto(`/runs/${MOCK_RUN_ID}/report`)
  await expect(page.getByRole('heading', { name: 'Отчёт о качестве' })).toBeVisible()
  await expect(page.getByText('До ручных правок')).toBeVisible()
  await expect(page.getByText('Актуальное состояние')).toBeVisible()
})
