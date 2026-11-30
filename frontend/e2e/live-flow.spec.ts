import { expect, test } from '@playwright/test'
import { fileURLToPath } from 'node:url'

test('импорт, матрица, происхождение, ручная привязка и выгрузка через Compose', async ({ page, request }) => {
  await page.goto('/')
  const files = {
    fo1: 'FO1.csv', fo2: 'FO2.csv', bo1: 'BO1.csv', bo2: 'BO2.csv',
    bo1_portfolio: 'BO1_portfolio.csv', bo2_cashflows: 'BO2_cashflows.csv',
  }
  for (const [dataset, name] of Object.entries(files)) {
    await page.getByLabel(`Файл ${dataset}`, { exact: true })
      .setInputFiles(fileURLToPath(new URL(`../../fixtures/${name}`, import.meta.url)))
  }
  await page.getByRole('button', { name: 'Загрузить и обработать' }).click()
  await page.getByRole('link', { name: /Матрица сделок/ }).click()
  await page.getByRole('link', { name: 'GID-55555555' }).click()
  await page.getByRole('tab', { name: 'Data Lineage' }).click()
  await expect(page.locator('summary strong').getByText('f2_missing_bo', { exact: true })).toBeVisible()

  const apiPath = '/api/v1' + new URL(page.url()).pathname
  const lineage = await (await request.get(`${apiPath}/lineage`)).json()
  const parent = lineage.items.find((item: { row: { local_id: string } }) => item.row.local_id === 'f2_missing_bo')
  expect(parent).toBeDefined()
  const runPath = apiPath.split('/deals/')[0]
  const anomalies = await (await request.get(`${runPath}/anomalies?code=missing_reference&status=open`)).json()
  expect(anomalies.items).toHaveLength(1)
  await page.goto(`${runPath.replace('/api/v1', '')}/anomalies/${anomalies.items[0].id}`)
  await page.getByLabel(/UUID родительской строки/).fill(parent.row.id)
  await page.getByRole('textbox', { name: /Причина решения/ }).fill('Контрольная ручная привязка')
  await page.getByRole('button', { name: 'Проверить и подтвердить' }).click()
  await page.getByRole('button', { name: 'Подтвердить', exact: true }).click()
  await expect(page.getByText('Аномалия закрыта')).toBeVisible()

  await page.getByRole('link', { name: 'Отчёт', exact: true }).click()
  await expect(page.getByText('Ревизия 1')).toBeVisible()
  const report = await (await request.get(`${runPath}/report`)).json()
  expect(report.automatic.route_complete_deals.numerator).toBe(4)
  expect(report.current.route_complete_deals.numerator).toBe(5)
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: 'Скачать матрицу CSV' }).click(),
  ])
  expect(download.suggestedFilename()).toMatch(/^matrix-.*\.csv$/)
  expect(await download.failure()).toBeNull()
})
