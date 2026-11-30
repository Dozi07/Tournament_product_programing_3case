import { Link, useParams, useSearchParams } from 'react-router-dom'
import type { AmountCheckStatus, DealsFilters, RouteStatus } from '../../api/contracts'
import { useDeals, useRun } from '../../api/queries'
import { PageHeader } from '../../components/PageHeader'
import { ErrorPanel, EmptyPanel, LoadingPanel } from '../../components/StatePanel'
import { StatusBadge } from '../../components/StatusBadge'
import { Pagination } from '../../components/Pagination'
import { Icon } from '../../components/Icon'
import { formatDecimal } from '../../lib/format'

const LIMIT = 25
const systems = ['fo1', 'fo2', 'bo1', 'bo2'] as const

export function DealsPage() {
  const { runId = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const filters: DealsFilters = {
    limit: LIMIT,
    offset: Math.max(0, Number(params.get('offset') || 0)),
    q: params.get('q') || '',
    product_type: params.get('product_type') || '',
    route_status: (params.get('route_status') || '') as RouteStatus | '',
    amount_check_status: (params.get('amount_check_status') || '') as AmountCheckStatus | '',
  }
  const deals = useDeals(runId, filters)
  const run = useRun(runId)

  function update(values: Record<string, string | number>) {
    const next = new URLSearchParams(params)
    Object.entries(values).forEach(([key, value]) => value === '' || value === 0 && key === 'offset' ? next.delete(key) : next.set(key, String(value)))
    if (!('offset' in values)) next.delete('offset')
    setParams(next)
  }

  return <div className="page-stack">
    <PageHeader eyebrow={deals.data ? `Ревизия ${deals.data.revision}` : run.data ? `Ревизия ${run.data.revision}` : undefined} title="Матрица сделок" description="Одна строка на канонический Global ID. Присутствие системы отделено от качества суммы и полноты маршрута." />
    <section className="filter-panel" aria-label="Фильтры сделок">
      <label className="search-field"><span>Global ID или номер</span><div><Icon name="search" /><input value={filters.q} placeholder="Например, GID-…" onChange={(event) => update({ q: event.target.value })} /></div></label>
      <label><span>Тип продукта</span><input value={filters.product_type} placeholder="Все типы" onChange={(event) => update({ product_type: event.target.value })} /></label>
      <label><span>Маршрут</span><select value={filters.route_status} onChange={(event) => update({ route_status: event.target.value })}><option value="">Все</option><option value="complete">Полный</option><option value="incomplete">Неполный</option><option value="unknown">Неизвестно</option><option value="conflict">Конфликт</option></select></label>
      <label><span>Сверка суммы</span><select value={filters.amount_check_status} onChange={(event) => update({ amount_check_status: event.target.value })}><option value="">Все</option><option value="pass">Совпадает</option><option value="fail">Расхождение</option><option value="not_checkable">Не проверено</option></select></label>
    </section>
    {run.data && run.data.status !== 'completed' ? <section className="state-panel"><Icon name="clock" /><div><h3>Витрина ещё недоступна</h3><p>Текущий статус запуска: <StatusBadge status={run.data.status} />. Откройте её после завершения обработки.</p><Link className="button button--secondary" to={`/runs/${runId}`}>Состояние запуска</Link></div></section> : deals.isPending ? <LoadingPanel label="Загружаем матрицу…" /> : deals.isError ? <ErrorPanel error={deals.error} onRetry={() => void deals.refetch()} /> : !deals.data.items.length ? <EmptyPanel title="Сделки не найдены">Измените фильтры или проверьте результаты импорта.</EmptyPanel> : <>
      <div className="table-wrap table-wrap--sticky"><table className="data-table deals-table"><thead><tr><th>Global ID</th><th>Сделка</th><th>Продукт</th><th className="amount-cell">Каноническая сумма</th><th>Сверка</th><th>Маршрут</th>{systems.map((system) => <th key={system}>{system.toUpperCase()}</th>)}<th>Аномалии</th></tr></thead><tbody>
        {deals.data.items.map((deal) => <tr key={deal.id}><td className="sticky-cell"><Link className="id-link" to={`/runs/${runId}/deals/${deal.id}`}>{deal.global_id}</Link></td><td>{deal.deal_no || '—'}</td><td>{deal.product_type || '—'}</td><td className="amount-cell"><strong>{formatDecimal(deal.canonical_amount, deal.currency)}</strong></td><td><StatusBadge status={deal.amount_check_status} /></td><td><StatusBadge status={deal.route_status} /></td>{systems.map((system) => <td key={system}><div className="system-cell"><StatusBadge status={deal.systems[system]?.status || 'unknown'} /><small>{deal.systems[system]?.component_count ?? 0}{deal.systems[system]?.expected_count !== null && deal.systems[system]?.expected_count !== undefined ? ` / ${deal.systems[system].expected_count}` : ''}</small></div></td>)}<td>{deal.open_anomaly_count ? <Link className="count-badge" to={`/runs/${runId}/anomalies?status=open`}>{deal.open_anomaly_count}</Link> : <span className="muted">0</span>}</td></tr>)}
      </tbody></table></div>
      <Pagination total={deals.data.total} limit={LIMIT} offset={filters.offset || 0} onChange={(value) => update({ offset: value })} />
    </>}
  </div>
}
