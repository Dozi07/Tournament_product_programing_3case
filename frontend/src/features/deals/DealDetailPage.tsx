import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { api } from '../../api/client'
import { queryKeys } from '../../api/queries'
import { PageHeader } from '../../components/PageHeader'
import { ErrorPanel, EmptyPanel, LoadingPanel } from '../../components/StatePanel'
import { StatusBadge } from '../../components/StatusBadge'
import { JsonView } from '../../components/JsonView'
import { formatDecimal, shortId } from '../../lib/format'
import { LineageTree } from './LineageTree'

const systems = ['fo1', 'fo2', 'bo1', 'bo2'] as const

export function DealDetailPage() {
  const { runId = '', dealId = '' } = useParams()
  const [tab, setTab] = useState<'tree' | 'lineage' | 'attributes'>('tree')
  const deal = useQuery({ queryKey: queryKeys.deal(runId, dealId), queryFn: () => api.getDeal(runId, dealId) })
  const lineage = useQuery({ queryKey: queryKeys.lineage(runId, dealId), queryFn: () => api.getLineage(runId, dealId), enabled: tab !== 'attributes' })
  if (deal.isPending) return <LoadingPanel label="Загружаем карточку сделки…" />
  if (deal.isError) return <ErrorPanel error={deal.error} onRetry={() => void deal.refetch()} />
  const data = deal.data
  const rows = lineage.data?.items || data.members
  return <div className="page-stack">
    <div className="breadcrumbs"><Link to={`/runs/${runId}/deals`}>Сделки</Link><span>/</span><span>{data.global_id}</span></div>
    <PageHeader eyebrow={data.deal_no || 'Номер не указан'} title={data.global_id} description={`${data.product_type || 'Тип не указан'} · ${data.currency || 'валюта не указана'}`} actions={<div className="header-badges"><StatusBadge status={data.route_status} /><StatusBadge status={data.amount_check_status} /></div>} />
    <section className="summary-grid">
      <article className="summary-card summary-card--primary"><span>Каноническая сумма</span><strong>{formatDecimal(data.canonical_amount, data.currency)}</strong><small>Источник — подтверждённая корневая запись</small></article>
      <article className="summary-card"><span>Маршрут</span><StatusBadge status={data.route_status} /><small>Полнота применимой цепочки</small></article>
      <article className="summary-card"><span>Сверка величины</span><StatusBadge status={data.amount_check_status} /><small>Отдельно от идентификации</small></article>
      <article className="summary-card"><span>Открытые аномалии</span><strong>{data.open_anomaly_count}</strong><Link to={`/runs/${runId}/anomalies?status=open`}>Перейти к разбору</Link></article>
    </section>
    <section className="section-block">
      <div className="section-heading"><div><h2>Системы и компоненты</h2><p>«Не требуется» — нормальное состояние для неприменимого BO-маршрута.</p></div></div>
      <div className="system-grid">{systems.map((system) => { const item = data.systems[system]; return <article key={system}><div><strong>{system.toUpperCase()}</strong><StatusBadge status={item.status} /></div><dl><div><dt>Компоненты</dt><dd>{item.component_count}{item.expected_count !== null ? ` / ${item.expected_count}` : ''}</dd></div><div><dt>Сумма</dt><dd>{formatDecimal(item.amount, item.currency)}</dd></div></dl></article> })}</div>
    </section>
    <section className="section-block">
      <div className="section-heading"><div><h2>Проверки качества</h2><p>Каждая проверка показывает точное правило и допуск сервера.</p></div></div>
      {data.checks.length ? <div className="table-wrap"><table className="data-table"><thead><tr><th>Правило</th><th>Статус</th><th>Разница</th><th>Допуск</th></tr></thead><tbody>{data.checks.map((check) => <tr key={check.rule_code}><td><code>{check.rule_code}</code></td><td><StatusBadge status={check.status} /></td><td>{formatDecimal(check.delta, check.currency)}</td><td>{formatDecimal(check.tolerance, check.currency)}</td></tr>)}</tbody></table></div> : <EmptyPanel title="Проверок нет">API не вернул проверок для этой сделки.</EmptyPanel>}
    </section>
    <section className="section-block">
      <div className="tabs" role="tablist"><button role="tab" aria-selected={tab === 'tree'} className={tab === 'tree' ? 'active' : ''} onClick={() => setTab('tree')}>Дерево состава</button><button role="tab" aria-selected={tab === 'lineage'} className={tab === 'lineage' ? 'active' : ''} onClick={() => setTab('lineage')}>Data Lineage</button><button role="tab" aria-selected={tab === 'attributes'} className={tab === 'attributes' ? 'active' : ''} onClick={() => setTab('attributes')}>Атрибуты</button></div>
      {tab === 'attributes' ? <JsonView value={data.attributes} label="Атрибуты сделки" /> : lineage.isPending ? <LoadingPanel label="Загружаем происхождение данных…" /> : lineage.isError ? <ErrorPanel error={lineage.error} onRetry={() => void lineage.refetch()} /> : !rows.length ? <EmptyPanel title="Связей нет">API не вернул исходные строки.</EmptyPanel> : tab === 'tree' ? <LineageTree rows={rows} runId={runId} /> : <div className="lineage-list">{rows.map((item) => <details className="lineage-row" key={item.row.id}><summary><span className="dataset-tag">{item.row.dataset}</span><div><strong>{item.row.local_id || 'Без локального ID'}</strong><small>{item.row.filename}{item.row.sheet ? ` · ${item.row.sheet}` : ''} · строка {item.row.row_number}</small></div><div className="lineage-row__relation"><StatusBadge status={item.decision} /><code>{item.rule_code}</code><small>Родитель: {item.parent_row_id ? shortId(item.parent_row_id) : 'корень'}</small></div></summary><div className="compare-grid"><section><h3>Исходные значения</h3><JsonView value={item.row.raw} label="Исходные значения" /></section><section><h3>Нормализованные значения</h3><JsonView value={item.row.normalized} label="Нормализованные значения" /></section></div><Link className="text-link" to={`/runs/${runId}/rows/${item.row.id}`}>Полный снимок строки</Link></details>)}</div>}
    </section>
  </div>
}
