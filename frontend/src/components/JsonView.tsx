export function JsonView({ value, label = 'Поля' }: { value: Record<string, unknown>; label?: string }) {
  const entries = Object.entries(value)
  if (!entries.length) return <p className="muted">Нет данных</p>
  return <div className="json-view" aria-label={label}>
    {entries.map(([key, item]) => <div className="json-view__row" key={key}>
      <span>{key}</span>
      <code>{typeof item === 'object' ? JSON.stringify(item) : String(item ?? 'null')}</code>
    </div>)}
  </div>
}
