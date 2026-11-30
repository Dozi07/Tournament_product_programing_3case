import { Link, useParams } from 'react-router-dom'
import { useRun } from '../../api/queries'
import { PageHeader } from '../../components/PageHeader'
import { ErrorPanel, LoadingPanel } from '../../components/StatePanel'
import { StatusBadge } from '../../components/StatusBadge'
import { Icon } from '../../components/Icon'
import { formatDate, formatDuration } from '../../lib/format'

export function RunPage() {
  const { runId = '' } = useParams()
  const run = useRun(runId)
  if (run.isPending) return <LoadingPanel label="Проверяем состояние запуска…" />
  if (run.isError) return <ErrorPanel error={run.error} onRetry={() => void run.refetch()} />
  const data = run.data
  const active = data.status === 'queued' || data.status === 'processing'
  return <div className="page-stack">
    <PageHeader eyebrow={`Ревизия ${data.revision}`} title="Состояние запуска" description={`Создан ${formatDate(data.created_at)} · правила ${data.rules_version}`} actions={<StatusBadge status={data.status} />} />
    {active && <section className="progress-card" aria-live="polite"><span className="spinner" /><div><strong>{data.status === 'queued' ? 'Запуск ожидает обработки' : 'Обработка данных'}</strong><p>{data.stage || 'Сервер готовит следующий этап'}. Статус обновляется автоматически.</p></div></section>}
    {data.status === 'failed' && <section className="state-panel state-panel--error"><Icon name="alert" /><div><h3>Обработка завершилась с ошибкой</h3><p>{data.error?.message || 'Сервер не передал описание ошибки.'}</p>{data.error && <details><summary>Технические детали</summary><p>Код: {data.error.code} · Request ID: <code>{data.error.request_id}</code></p></details>}<Link className="button button--secondary" to="/import">Повторить импорт</Link></div></section>}
    {data.status === 'completed' && <div className="action-grid">
      <Link className="action-card" to={`/runs/${runId}/deals`}><Icon name="deals" /><div><strong>Матрица сделок</strong><span>Global ID, маршруты и суммы</span></div><Icon name="chevron" /></Link>
      <Link className="action-card" to={`/runs/${runId}/anomalies`}><Icon name="alert" /><div><strong>Аномалии</strong><span>Доказательства и ручные решения</span></div><Icon name="chevron" /></Link>
      <Link className="action-card" to={`/runs/${runId}/report`}><Icon name="report" /><div><strong>Отчёт о качестве</strong><span>До и после ручных правок</span></div><Icon name="chevron" /></Link>
    </div>}
    <section className="section-block">
      <div className="section-heading"><div><h2>Принятые файлы</h2><p>Статистика строк доступна после чтения сервером.</p></div><span>{data.files.length} файлов</span></div>
      <div className="table-wrap"><table className="data-table"><thead><tr><th>Набор</th><th>Файл</th><th>Прочитано</th><th>Отклонено</th></tr></thead><tbody>{data.files.length ? data.files.map((file) => <tr key={file.id}><td><span className="dataset-tag">{file.dataset}</span></td><td>{file.filename}</td><td>{file.rows_read?.toLocaleString('ru-RU') ?? '—'}</td><td className={file.rows_rejected ? 'text-danger' : ''}>{file.rows_rejected?.toLocaleString('ru-RU') ?? '—'}</td></tr>) : <tr><td colSpan={4} className="empty-cell">Сводка появится после приёма файлов сервером.</td></tr>}</tbody></table></div>
    </section>
    <section className="meta-strip"><div><span>Начало</span><strong>{formatDate(data.created_at)}</strong></div><div><span>Завершение</span><strong>{formatDate(data.finished_at)}</strong></div><div><span>Время обработки</span><strong>{formatDuration(data.processing_ms)}</strong></div><div><span>Ревизия</span><strong>{data.revision}</strong></div></section>
  </div>
}
