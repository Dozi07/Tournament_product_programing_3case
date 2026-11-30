export function Pagination({ total, limit, offset, onChange }: { total: number; limit: number; offset: number; onChange: (offset: number) => void }) {
  const start = total === 0 ? 0 : offset + 1
  const end = Math.min(offset + limit, total)
  return <nav className="pagination" aria-label="Постраничная навигация">
    <span>{start}–{end} из {total.toLocaleString('ru-RU')}</span>
    <div>
      <button className="button button--secondary button--small" type="button" disabled={offset <= 0} onClick={() => onChange(Math.max(0, offset - limit))}>Назад</button>
      <button className="button button--secondary button--small" type="button" disabled={offset + limit >= total} onClick={() => onChange(offset + limit)}>Далее</button>
    </div>
  </nav>
}
