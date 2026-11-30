import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { StatusBadge } from './StatusBadge'

describe('StatusBadge', () => {
  it('показывает not_applicable как нормальное отдельное состояние', () => {
    render(<StatusBadge status="not_applicable" />)
    expect(screen.getByText('Не требуется')).toBeVisible()
    expect(screen.queryByText('Нет')).not.toBeInTheDocument()
  })
})
