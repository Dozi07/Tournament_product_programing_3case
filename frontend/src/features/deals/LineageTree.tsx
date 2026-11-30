import { Link } from 'react-router-dom'
import type { LineageRow } from '../../api/contracts'
import { StatusBadge } from '../../components/StatusBadge'
import { shortId } from '../../lib/format'

function TreeNode({ item, childrenByParent, runId, visited }: { item: LineageRow; childrenByParent: Map<string | null, LineageRow[]>; runId: string; visited: Set<string> }) {
  const cycle = visited.has(item.row.id)
  const nextVisited = new Set(visited).add(item.row.id)
  const children = cycle ? [] : childrenByParent.get(item.row.id) || []
  return <li>
    <div className="tree-card">
      <div className="tree-card__dataset">{item.row.dataset}</div>
      <div><strong>{item.row.local_id || 'Без локального ID'}</strong><span>{item.row.filename} · строка {item.row.row_number}</span></div>
      <div className="tree-card__rule"><StatusBadge status={item.decision} /><code>{item.rule_code}</code></div>
      <Link className="text-link" to={`/runs/${runId}/rows/${item.row.id}`}>Открыть</Link>
    </div>
    {cycle && <p className="field-error">Обнаружен цикл связей у {shortId(item.row.id)}</p>}
    {children.length > 0 && <ul>{children.map((child) => <TreeNode key={child.row.id} item={child} childrenByParent={childrenByParent} runId={runId} visited={nextVisited} />)}</ul>}
  </li>
}

export function LineageTree({ rows, runId }: { rows: LineageRow[]; runId: string }) {
  const ids = new Set(rows.map((item) => item.row.id))
  const childrenByParent = new Map<string | null, LineageRow[]>()
  rows.forEach((item) => {
    const parent = item.parent_row_id && ids.has(item.parent_row_id) ? item.parent_row_id : null
    childrenByParent.set(parent, [...(childrenByParent.get(parent) || []), item])
  })
  const roots = childrenByParent.get(null) || []
  return <ul className="lineage-tree">{roots.map((root) => <TreeNode key={root.row.id} item={root} childrenByParent={childrenByParent} runId={runId} visited={new Set()} />)}</ul>
}
