import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../../api/client'
import type { RunStatus, UploadFiles } from '../../api/contracts'
import { useRuns } from '../../api/queries'
import { PageHeader } from '../../components/PageHeader'
import { ErrorPanel, EmptyPanel, LoadingPanel } from '../../components/StatePanel'
import { StatusBadge } from '../../components/StatusBadge'
import { Pagination } from '../../components/Pagination'
import { formatDate, formatDuration } from '../../lib/format'
import { ImportForm } from './ImportForm'

const LIMIT = 10

export function ImportPage() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const offset = Math.max(0, Number(params.get('offset') || 0))
  const status = (params.get('status') || '') as RunStatus | ''
  const runs = useRuns({ limit: LIMIT, offset, status })
  const createRun = useMutation({
    mutationFn: (files: UploadFiles) => api.createRun(files),
    onSuccess: (run) => navigate(`/runs/${run.id}`),
  })

  function update(values: Record<string, string | number>) {
    const next = new URLSearchParams(params)
    Object.entries(values).forEach(([key, value]) => value === '' ? next.delete(key) : next.set(key, String(value)))
    setParams(next)
  }

  return <div className="page-stack">
    <PageHeader eyebrow="Новый запуск" title="Импорт исходных данных" description="Загрузите четыре основные выгрузки и, при наличии, дочерние позиции и денежные потоки." />
    {createRun.isError && <ErrorPanel error={createRun.error} />}
    <ImportForm pending={createRun.isPending} onSubmit={(files) => createRun.mutate(files)} />

    <section className="section-block">
      <div className="section-heading">
        <div><h2>История запусков</h2><p>Можно вернуться к обработке по прямой ссылке после обновления страницы.</p></div>
        <label className="select-field"><span className="visually-hidden">Статус запуска</span><select value={status} onChange={(event) => update({ status: event.target.value, offset: 0 })}><option value="">Все статусы</option><option value="queued">В очереди</option><option value="processing">Обработка</option><option value="completed">Готово</option><option value="failed">Ошибка</option></select></label>
      </div>
      {runs.isPending ? <LoadingPanel label="Загружаем историю…" /> : runs.isError ? <ErrorPanel error={runs.error} onRetry={() => void runs.refetch()} /> : !runs.data.items.length ? <EmptyPanel title="Запусков пока нет">Выберите файлы выше, чтобы создать первый запуск.</EmptyPanel> : <>
        <div className="table-wrap"><table className="data-table runs-table"><thead><tr><th>Создан</th><th>Состояние</th><th>Этап</th><th>Файлы</th><th>Версия правил</th><th>Время</th><th><span className="visually-hidden">Действия</span></th></tr></thead><tbody>
          {runs.data.items.map((run) => <tr key={run.id}><td><strong>{formatDate(run.created_at)}</strong><code className="block-id">{run.id}</code></td><td><StatusBadge status={run.status} /></td><td>{run.stage || '—'}</td><td>{run.files.length || '—'}</td><td>{run.rules_version}</td><td>{formatDuration(run.processing_ms)}</td><td><Link className="text-link" to={`/runs/${run.id}`}>Открыть</Link></td></tr>)}
        </tbody></table></div>
        <Pagination total={runs.data.total} limit={LIMIT} offset={offset} onChange={(value) => update({ offset: value })} />
      </>}
    </section>
  </div>
}
