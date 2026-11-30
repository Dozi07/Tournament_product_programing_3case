import { describe, expect, it } from 'vitest'
import { formatDecimal, formatRate } from './format'

describe('банковские форматтеры', () => {
  it('форматирует decimal-string без преобразования в Number', () => {
    expect(formatDecimal('9007199254740993.0010', 'RUB')).toBe('9\u00a0007\u00a0199\u00a0254\u00a0740\u00a0993,0010 RUB')
  })

  it('не подменяет null нулём', () => {
    expect(formatDecimal(null, 'RUB')).toBe('—')
    expect(formatRate(null)).toBe('Нет знаменателя')
  })
})
