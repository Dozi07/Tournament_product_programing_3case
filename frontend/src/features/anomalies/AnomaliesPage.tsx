import { Link, useParams, useSearchParams } from 'react-router-dom'
import type { AnomaliesFilters } from '../../api/contracts'
import { useAnomalies } from '../../api/queries'
import { PageHeader } from '../../components/PageHeader'
import { ErrorPanel, EmptyPanel, LoadingPanel } from '../../components/StatePanel'
import { StatusBadge } from '../../components/StatusBadge'
import { Pagination } from '../../components/Pagination'
import { formatDate, shortId } from '../../lib/format'

const LIMIT = 25

export function AnomaliesPage() {
  const { runId = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const filters: AnomaliesFilters = {
    limit: LIMIT,
    offset: Math.max(0, Number(params.get('offset') || 0)),
    status: (params.get('status') || '') as AnomaliesFilters['status'],
    severity: (params.get('severity') || '') as AnomaliesFilters['severity'],
    code: params.get('code') || '',
    source: params.get('source') || '',
  }
  const anomalies = useAnomalies(runId, filters)
  function update(values: Record<string, string | number>) {
    const next = new URLSearchParams(params)
    Object.entries(values).forEach(([key, value]) => value === '' || value === 0 && key === 'offset' ? next.delete(key) : next.set(key, String(value)))
    if (!('offset' in values)) next.delete('offset')
    setParams(next)
  }

  return <div className="page-stack">
    <PageHeader eyebrow={anomalies.data ? `Ревизия ${anomalies.data.revision}` : undefined} title="Аномалии" description="Проблемы идентификации и качества с доказательствами, кандидатами и историей решений." />
    <section className="filter-panel filter-panel--anomalies" aria-label="Фильтры аномалий">
      <label><span>Состояние</span><select value={filters.status} onChange={(event) => update({ status: event.target.value })}><option value="">Все</option><option value="open">Открытые</option><option value="resolved">Закрытые</option></select></label>
      <label><span>Важность</span><select value={filters.severity} onChange={(event) => update({ severity: event.target.value })}><option value="">Все</option><option value="error">Ошибка</option><option value="warning">Предупреждение</option></select></label>
      <label><span>Код</span><input value={filters.code} placeholder="missing_reference" onChange={(event) => update({ code: event.target.value })} /></label>
      <label><span>Источник</span><select value={filters.source} onChange={(event) => update({ source: event.target.value })}><option value="">Все системы</option><option value="fo1">FO1</option><option value="fo2">FO2</option><option value="bo1">BO1</option><option value="bo2">BO2</option><option value="bo1_portfolio">BO1 portfolio</option><option value="bo2_cashflows">BO2 cashflows</option></select></label>
    </section>
    {anomalies.isPending ? <LoadingPanel label="Загружаем аномалии…" /> : anomalies.isError ? <ErrorPanel error={anomalies.error} onRetry={() => void anomalies.refetch()} /> : !anomalies.data.items.length ? <EmptyPanel title="Аномалий не найдено">Для выбранных фильтров нет результатов.</EmptyPanel> : <>
      <div className="anomaly-list">{anomalies.data.items.map((item) => <Link className="anomaly-card" key={item.id} to={`/runs/${runId}/anomalies/${item.id}`}>
        <div className="anomaly-card__icon" data-severity={item.severity}>!</div>
        <div className="anomaly-card__main"><div><code>{item.code}</code><StatusBadge status={item.severity} /><StatusBadge status={item.status} /></div><strong>{item.message}</strong><span>{item.row_ids.length} исходных строк{item.deal_id ? ` · сделка ${shortId(item.deal_id)}` : ' · без привязанной сделки'}</span></div>
        <div className="anomaly-card__side"><span>{item.history?.[0] ? formatDate(item.history[0].created_at) : 'Требует решения'}</span><span className="text-link">Открыть</span></div>
      </Link>)}</div>
      <Pagination total={anomalies.data.total} limit={LIMIT} offset={filters.offset || 0} onChange={(value) => update({ offset: value })} />
    </>}
  </div>
}
