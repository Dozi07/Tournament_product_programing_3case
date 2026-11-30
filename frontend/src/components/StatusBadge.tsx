import type { AmountCheckStatus, RouteStatus, RunStatus, SystemPresence } from '../api/contracts'
import { Icon, type IconName } from './Icon'

type Status = RunStatus | RouteStatus | AmountCheckStatus | SystemPresence | 'open' | 'resolved' | 'warning' | 'error' | 'auto' | 'manual' | string

const labels: Record<string, string> = {
  queued: 'В очереди', processing: 'Обработка', completed: 'Готово', failed: 'Ошибка',
  complete: 'Полный', incomplete: 'Неполный', unknown: 'Неизвестно', conflict: 'Конфликт',
  pass: 'Совпадает', fail: 'Расхождение', not_checkable: 'Не проверено',
  present: 'Есть', missing: 'Нет', partial: 'Частично', not_applicable: 'Не требуется',
  open: 'Открыта', resolved: 'Закрыта', warning: 'Предупреждение', error: 'Ошибка',
  auto: 'Автоматически', manual: 'Вручную',
}

const tones: Record<string, string> = {
  queued: 'neutral', processing: 'info', completed: 'success', failed: 'danger',
  complete: 'success', incomplete: 'warning', unknown: 'neutral', conflict: 'danger',
  pass: 'success', fail: 'danger', not_checkable: 'neutral',
  present: 'success', missing: 'danger', partial: 'warning', not_applicable: 'subtle',
  open: 'warning', resolved: 'success', warning: 'warning', error: 'danger',
  auto: 'info', manual: 'violet',
}

const icons: Record<string, IconName> = {
  queued: 'clock', processing: 'clock', completed: 'check', failed: 'close',
  complete: 'check', incomplete: 'alert', conflict: 'alert',
  pass: 'check', fail: 'close', missing: 'close', partial: 'alert',
  open: 'alert', resolved: 'check', warning: 'alert', error: 'close',
  auto: 'link', manual: 'link',
}

export function StatusBadge({ status, label }: { status: Status; label?: string }) {
  const icon = icons[status]
  return <span className={`badge badge--${tones[status] || 'neutral'}`}>
    {icon ? <Icon name={icon} /> : <span className="badge__dot" />}
    {label || labels[status] || status}
  </span>
}
