import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ImportForm } from './ImportForm'

describe('ImportForm', () => {
  it('разрешает запуск только после выбора четырёх обязательных файлов', async () => {
    const user = userEvent.setup()
    const submit = vi.fn()
    render(<ImportForm pending={false} onSubmit={submit} />)
    const button = screen.getByRole('button', { name: /загрузить и обработать/i })
    expect(button).toBeDisabled()
    for (const dataset of ['fo1', 'fo2', 'bo1', 'bo2']) {
      await user.upload(screen.getByLabelText(`Файл ${dataset}`), new File(['id\n1'], `${dataset}.csv`, { type: 'text/csv' }))
    }
    expect(button).toBeEnabled()
    await user.click(button)
    expect(submit).toHaveBeenCalledTimes(1)
  })

  it('отклоняет неподдерживаемое расширение до отправки', async () => {
    const user = userEvent.setup({ applyAccept: false })
    render(<ImportForm pending={false} onSubmit={vi.fn()} />)
    await user.upload(screen.getByLabelText('Файл fo1'), new File(['x'], 'FO1.txt', { type: 'text/plain' }))
    expect(screen.getByRole('alert')).toHaveTextContent('только файлы .csv и .xlsx')
  })
})
