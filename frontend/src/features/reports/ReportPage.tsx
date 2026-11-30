import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { api } from '../../api/client'
import type { Metrics } from '../../api/contracts'
import { queryKeys } from '../../api/queries'
import { PageHeader } from '../../components/PageHeader'
import { ErrorPanel, EmptyPanel, LoadingPanel } from '../../components/StatePanel'
import { Icon } from '../../components/Icon'
import { formatDuration } from '../../lib/format'
import { MetricCard } from './MetricCard'

const ratioMetrics: Array<{ key: keyof Pick<Metrics, 'linked_trade_rows' | 'route_complete_deals' | 'strict_raw_one_to_one_deals' | 'strict_raw_one_to_one_rows'>; title: string; help: string }> = [
  { key: 'linked_trade_rows', title: 'Привязанные строки сделок', help: 'Строки основных источников, для которых определена бизнес-сделка.' },
  { key: 'route_complete_deals', title: 'Полный маршрут', help: 'Сделки со всеми компонентами применимого BO-маршрута.' },
  { key: 'strict_raw_one_to_one_deals', title: 'Строгое 1:1 · сделки', help: 'Одна FO1, одна FO2 и одна применимая BO до свёртки.' },
  { key: 'strict_raw_one_to_one_rows', title: 'Строгое 1:1 · строки', help: 'Исходные строки, входящие в строгие 1:1 сделки.' },
]

function MetricsColumn({ title, badge, metrics }: { title: string; badge: string; metrics: Metrics }) {
  return <section className="report-column"><header><div><span>{badge}</span><h2>{title}</h2></div></header><div className="metric-stack">{ratioMetrics.map((item) => <MetricCard key={item.key} title={item.title} value={metrics[item.key]} help={item.help} />)}</div><div className="count-grid"><div><span>Составных групп</span><strong>{metrics.raw_split_deals.toLocaleString('ru-RU')}</strong></div><div><span>Свёрнуто в Global ID</span><strong>{metrics.consolidated_split_deals.toLocaleString('ru-RU')}</strong></div><div><span>Не разрешено</span><strong>{metrics.unresolved_split_deals.toLocaleString('ru-RU')}</strong></div><div><span>Открытых аномалий</span><strong>{metrics.open_anomalies.toLocaleString('ru-RU')}</strong></div><div><span>Затронуто строк</span><strong>{metrics.affected_rows.toLocaleString('ru-RU')}</strong></div></div></section>
}

function Distribution({ title, data }: { title: string; data: Record<string, number> }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1])
  const max = Math.max(...entries.map(([, value]) => value), 1)
  return <section className="distribution"><h3>{title}</h3>{entries.length ? <div>{entries.map(([key, value]) => <div className="distribution__row" key={key}><code>{key}</code><span><i style={{ width: `${value / max * 100}%` }} /></span><strong>{value.toLocaleString('ru-RU')}</strong></div>)}</div> : <p className="muted">Нет данных</p>}</section>
}

export function ReportPage() {
  const { runId = '' } = useParams()
  const report = useQuery({ queryKey: queryKeys.report(runId), queryFn: () => api.getReport(runId) })
  const [exportError, setExportError] = useState<unknown>(null)
  const [exporting, setExporting] = useState(false)
  async function download() {
    setExportError(null); setExporting(true)
    try { await api.downloadMatrix(runId) } catch (error) { setExportError(error) } finally { setExporting(false) }
  }
  if (report.isPending) return <LoadingPanel label="Формируем отчёт…" />
  if (report.isError) return <ErrorPanel error={report.error} onRetry={() => void report.refetch()} />
  const data = report.data
  return <div className="page-stack">
    <PageHeader eyebrow={`Ревизия ${data.revision}`} title="Отчёт о качестве" description="Автоматический снимок сохранён отдельно от актуального состояния после ручных решений." actions={<button className="button button--primary" type="button" onClick={() => void download()} disabled={exporting}><Icon name="download" />{exporting ? 'Готовим CSV…' : 'Скачать матрицу CSV'}</button>} />
    {exportError !== null && <ErrorPanel error={exportError} onRetry={() => void download()} />}
    <section className="report-meta"><div><span>Версия правил</span><strong>{data.rules_version}</strong></div><div><span>Время обработки</span><strong>{formatDuration(data.processing_ms)}</strong></div><div><span>Текущая ревизия</span><strong>{data.revision}</strong></div><div><span>Строк во входах</span><strong>{Object.values(data.input_rows_by_dataset).reduce((sum, value) => sum + value, 0).toLocaleString('ru-RU')}</strong></div></section>
    <div className="report-note"><Icon name="report" /><p><strong>Порог 60% не трактуется как автоматическая приёмка.</strong> Формула официального зачёта требует уточнения. Ниже показаны исходные числители, знаменатели и доли без подмены строгого 1:1 покрытием связей.</p></div>
    <div className="report-compare"><MetricsColumn title="До ручных правок" badge="AUTOMATIC" metrics={data.automatic} /><MetricsColumn title="Актуальное состояние" badge="CURRENT" metrics={data.current} /></div>
    <section className="section-block"><div className="section-heading"><div><h2>Распределения качества</h2><p>Все значения рассчитаны API для текущего запуска.</p></div></div><div className="distribution-grid"><Distribution title="Открытые аномалии по коду" data={data.open_anomalies_by_code} /><Distribution title="Проверки сумм" data={data.amount_checks_by_status} /><Distribution title="Строки по источникам" data={data.input_rows_by_dataset} /></div></section>
    <section className="section-block"><div className="section-heading"><div><h2>Пропуски обязательных полей</h2><p>Разрез по источникам и нормализованным полям.</p></div></div>{Object.keys(data.missing_fields_by_dataset).length ? <div className="missing-grid">{Object.entries(data.missing_fields_by_dataset).map(([dataset, fields]) => <article key={dataset}><h3>{dataset}</h3><dl>{Object.entries(fields).map(([field, count]) => <div key={field}><dt><code>{field}</code></dt><dd>{count.toLocaleString('ru-RU')}</dd></div>)}</dl></article>)}</div> : <EmptyPanel title="Пропусков нет">API не сообщил о пропусках обязательных полей.</EmptyPanel>}</section>
  </div>
}
