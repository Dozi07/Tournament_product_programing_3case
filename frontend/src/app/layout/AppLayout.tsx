import { useState } from 'react'
import { NavLink, Outlet, useLocation, useParams } from 'react-router-dom'
import { Icon, type IconName } from '../../components/Icon'

const baseItems: Array<{ to: string; label: string; icon: IconName; end?: boolean }> = [
  { to: '/import', label: 'Импорт', icon: 'upload' },
]

export function AppLayout() {
  const { runId } = useParams()
  const location = useLocation()
  const urlRun = location.pathname.match(/\/runs\/([^/]+)/)?.[1]
  const activeRun = runId || urlRun
  const [open, setOpen] = useState(false)
  const runItems: Array<{ to: string; label: string; icon: IconName }> = activeRun ? [
    { to: `/runs/${activeRun}`, label: 'Запуск', icon: 'clock' },
    { to: `/runs/${activeRun}/deals`, label: 'Сделки', icon: 'deals' },
    { to: `/runs/${activeRun}/anomalies`, label: 'Аномалии', icon: 'alert' },
    { to: `/runs/${activeRun}/report`, label: 'Отчёт', icon: 'report' },
  ] : []
  const items = [...baseItems, ...runItems]

  return <div className="app-shell">
    <header className="topbar">
      <button className="icon-button topbar__menu" aria-label="Открыть меню" onClick={() => setOpen((value) => !value)}><Icon name="menu" /></button>
      <div className="brand"><span className="brand__mark">К</span><div><strong>Контур сделок</strong><small>Сквозная идентификация</small></div></div>
      <div className="topbar__context">
        <span className="api-indicator"><span />API / v1</span>
        {activeRun && <span className="run-chip">Запуск <code>{activeRun.slice(0, 8)}</code></span>}
      </div>
    </header>
    <aside className={`sidebar ${open ? 'sidebar--open' : ''}`}>
      <nav aria-label="Основная навигация">
        {items.map((item) => <NavLink key={item.to} to={item.to} end={item.to === '/import' || item.to === `/runs/${activeRun}`} onClick={() => setOpen(false)} className={({ isActive }) => `nav-link ${isActive ? 'nav-link--active' : ''}`}>
          <Icon name={item.icon} /><span>{item.label}</span>
        </NavLink>)}
      </nav>
      <div className="sidebar__note">
        <strong>Рабочий контур</strong>
        <p>Идентификация, качество и ручные решения разделены.</p>
      </div>
    </aside>
    {open && <button className="sidebar-backdrop" aria-label="Закрыть меню" onClick={() => setOpen(false)} />}
    <main className="main-content"><Outlet /></main>
  </div>
}
