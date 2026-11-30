import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { api } from '../../api/client'
import { queryKeys, useRun } from '../../api/queries'
import { PageHeader } from '../../components/PageHeader'
import { ErrorPanel, EmptyPanel, LoadingPanel } from '../../components/StatePanel'
import { StatusBadge } from '../../components/StatusBadge'
import { JsonView } from '../../components/JsonView'
import { formatDate } from '../../lib/format'
import { CorrectionPanel } from './CorrectionPanel'

export function AnomalyDetailPage() {
  const { runId = '', anomalyId = '' } = useParams()
  const run = useRun(runId)
  const anomaly = useQuery({ queryKey: queryKeys.anomaly(runId, anomalyId), queryFn: () => api.getAnomaly(runId, anomalyId) })
  if (anomaly.isPending || run.isPending) return <LoadingPanel label="Загружаем доказательства…" />
  if (anomaly.isError) return <ErrorPanel error={anomaly.error} onRetry={() => void anomaly.refetch()} />
  if (run.isError) return <ErrorPanel error={run.error} onRetry={() => void run.refetch()} />
  const data = anomaly.data
  const refreshConflict = () => { void Promise.all([run.refetch(), anomaly.refetch()]) }
  return <div className="page-stack">
    <div className="breadcrumbs"><Link to={`/runs/${runId}/anomalies`}>Аномалии</Link><span>/</span><span>{data.code}</span></div>
    <PageHeader eyebrow={data.id} title={data.message} description={`Код правила: ${data.code}`} actions={<div className="header-badges"><StatusBadge status={data.severity} /><StatusBadge status={data.status} /></div>} />
    <section className="evidence-grid">
      <article><span>Затронутые строки</span><strong>{data.row_ids.length}</strong><div>{data.row_ids.map((id) => <Link key={id} to={`/runs/${runId}/rows/${id}`}>{id}</Link>)}</div></article>
      <article><span>Связанная сделка</span>{data.deal_id ? <Link className="id-link" to={`/runs/${runId}/deals/${data.deal_id}`}>{data.deal_id}</Link> : <strong>Не определена</strong>}</article>
      <article><span>Ревизия контекста</span><strong>{run.data.revision}</strong><small>Проверяется при сохранении команды</small></article>
    </section>
    <section className="section-block"><div className="section-heading"><div><h2>Доказательства</h2><p>Детали сформированы серверным правилом.</p></div></div><JsonView value={data.details} /></section>
    <section className="section-block">
      <div className="section-heading"><div><h2>Кандидаты</h2><p>Совпавшие и конфликтующие признаки показаны отдельно.</p></div><span>{data.candidates?.length || 0}</span></div>
      {data.candidates?.length ? <div className="candidate-grid">{data.candidates.map((candidate) => <article key={candidate.row_id}><div className="candidate-grid__top"><code>{candidate.row_id}</code><span className="dataset-tag">{candidate.rule_code}</span></div><div className="candidate-signals"><div><strong>Совпадает</strong>{candidate.matching_fields.length ? candidate.matching_fields.map((field) => <span key={field} className="signal signal--match">✓ {field}</span>) : <span className="muted">Нет признаков</span>}</div><div><strong>Противоречит</strong>{candidate.conflicting_fields.length ? candidate.conflicting_fields.map((field) => <span key={field} className="signal signal--conflict">× {field}</span>) : <span className="muted">Нет конфликтов</span>}</div></div></article>)}</div> : <EmptyPanel title="Кандидатов нет">Для этой аномалии сервер не опубликовал подходящие строки.</EmptyPanel>}
    </section>
    <CorrectionPanel runId={runId} anomaly={data} revision={run.data.revision} onConflictRefresh={refreshConflict} />
    <section className="section-block">
      <div className="section-heading"><div><h2>История решений</h2><p>Автор, причина и значения до/после приходят от API.</p></div></div>
      {data.history?.length ? <ol className="history-list">{data.history.map((event) => <li key={event.id}><div className="history-list__rail"><span /></div><article><div><strong>{event.action}</strong><span>{formatDate(event.created_at)} · {event.actor}</span></div><p>{event.reason}</p><div className="compare-grid"><section><h3>До</h3><JsonView value={event.before} /></section><section><h3>После</h3><JsonView value={event.after} /></section></div></article></li>)}</ol> : <EmptyPanel title="История пуста">Для аномалии ещё не было подтверждённых ручных решений.</EmptyPanel>}
    </section>
  </div>
}
