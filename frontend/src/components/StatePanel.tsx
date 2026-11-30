import type { ReactNode } from 'react'
import { readableError } from '../api/errors'
import { Icon } from './Icon'

export function LoadingPanel({ label = 'Загружаем данные…' }: { label?: string }) {
  return <div className="state-panel state-panel--compact" role="status"><span className="spinner" /> <span>{label}</span></div>
}

export function ErrorPanel({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const apiError = readableError(error)
  return <section className="state-panel state-panel--error" role="alert">
    <Icon name="alert" />
    <div>
      <h3>Не удалось получить данные</h3>
      <p>{apiError.message}</p>
      <details>
        <summary>Технические детали</summary>
        <dl className="details-list">
          <div><dt>Код</dt><dd>{apiError.code}</dd></div>
          {apiError.requestId && <div><dt>Request ID</dt><dd className="mono">{apiError.requestId}</dd></div>}
        </dl>
      </details>
      {onRetry && <button className="button button--secondary" type="button" onClick={onRetry}><Icon name="refresh" />Повторить</button>}
    </div>
  </section>
}

export function EmptyPanel({ title, children }: { title: string; children: ReactNode }) {
  return <section className="state-panel"><Icon name="database" /><div><h3>{title}</h3><p>{children}</p></div></section>
}
