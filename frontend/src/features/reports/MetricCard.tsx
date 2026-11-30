import type { CountRatio } from '../../api/contracts'
import { formatRate } from '../../lib/format'

export function MetricCard({ title, value, help }: { title: string; value: CountRatio; help: string }) {
  const width = value.rate === null ? 0 : Math.max(0, Math.min(100, value.rate * 100))
  return <article className="metric-card">
    <div><span>{title}</span><strong>{formatRate(value.rate)}</strong></div>
    <div className="metric-bar" aria-hidden="true"><span style={{ width: `${width}%` }} /></div>
    <p><b>{value.numerator.toLocaleString('ru-RU')}</b> из {value.denominator.toLocaleString('ru-RU')}</p>
    <small>{help}</small>
  </article>
}
