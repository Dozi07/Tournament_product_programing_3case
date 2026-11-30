import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { api } from '../../api/client'
import { JsonView } from '../../components/JsonView'
import { PageHeader } from '../../components/PageHeader'
import { ErrorPanel, LoadingPanel } from '../../components/StatePanel'

export function SourceRowPage() {
  const { runId = '', rowId = '' } = useParams()
  const row = useQuery({ queryKey: ['source-row', runId, rowId], queryFn: () => api.getSourceRow(runId, rowId) })
  if (row.isPending) return <LoadingPanel label="Загружаем исходную строку…" />
  if (row.isError) return <ErrorPanel error={row.error} onRetry={() => void row.refetch()} />
  const data = row.data
  return <div className="page-stack">
    <div className="breadcrumbs"><button className="link-button" type="button" onClick={() => history.back()}>Назад</button><span>/</span><Link to={`/runs/${runId}/deals`}>Сделки</Link></div>
    <PageHeader eyebrow={data.dataset.toUpperCase()} title={data.local_id || 'Строка без локального ID'} description={`${data.filename}${data.sheet ? ` · лист ${data.sheet}` : ''} · строка ${data.row_number}`} />
    <section className="source-meta"><div><span>ID строки</span><code>{data.id}</code></div><div><span>ID файла</span><code>{data.file_id}</code></div></section>
    <div className="compare-grid compare-grid--wide"><section className="section-block"><h2>Исходные значения</h2><p>Неизменяемый снимок из файла.</p><JsonView value={data.raw} /></section><section className="section-block"><h2>Нормализованные значения</h2><p>Представление, используемое правилами сопоставления.</p><JsonView value={data.normalized} /></section></div>
  </div>
}
