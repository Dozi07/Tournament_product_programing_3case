const dateTime = new Intl.DateTimeFormat('ru-RU', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

export function formatDate(value: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : dateTime.format(date)
}

export function formatDuration(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return '—'
  if (ms < 1000) return `${ms} мс`
  return `${(ms / 1000).toLocaleString('ru-RU', { maximumFractionDigits: 2 })} с`
}

export function formatDecimal(value: string | null, currency?: string | null): string {
  if (value === null) return '—'
  const match = value.trim().match(/^([+-]?)(\d+)(?:\.(\d+))?$/)
  if (!match) return `${value}${currency ? ` ${currency}` : ''}`
  const [, sign, integer, fraction] = match
  const grouped = integer.replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0')
  return `${sign}${grouped}${fraction !== undefined ? `,${fraction}` : ''}${currency ? ` ${currency}` : ''}`
}

export function formatRate(rate: number | null): string {
  if (rate === null) return 'Нет знаменателя'
  return new Intl.NumberFormat('ru-RU', { style: 'percent', maximumFractionDigits: 2 }).format(rate)
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} Б`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toLocaleString('ru-RU', { maximumFractionDigits: 1 })} КБ`
  return `${(bytes / 1024 / 1024).toLocaleString('ru-RU', { maximumFractionDigits: 1 })} МБ`
}

export function shortId(value: string, size = 8): string {
  if (value.length <= size * 2 + 1) return value
  return `${value.slice(0, size)}…${value.slice(-size)}`
}
