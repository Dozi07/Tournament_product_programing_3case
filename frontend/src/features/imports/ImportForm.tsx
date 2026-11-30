import { useMemo, useRef, useState, type DragEvent } from 'react'
import type { Dataset, UploadFiles } from '../../api/contracts'
import { formatFileSize } from '../../lib/format'
import { Icon } from '../../components/Icon'

interface Slot { dataset: Dataset; title: string; description: string; required: boolean }

const slots: Slot[] = [
  { dataset: 'fo1', title: 'FO1 · Бизнес-сделки', description: 'Корневые сделки и канонический Global ID', required: true },
  { dataset: 'fo2', title: 'FO2 · Компоненты', description: 'Состав и ссылки на родительские сделки', required: true },
  { dataset: 'bo1', title: 'BO1 · Бэк-офис', description: 'Первый применимый маршрут учёта', required: true },
  { dataset: 'bo2', title: 'BO2 · Бэк-офис', description: 'Альтернативный маршрут учёта', required: true },
  { dataset: 'bo1_portfolio', title: 'BO1 portfolio', description: 'Портфельные позиции', required: false },
  { dataset: 'bo2_cashflows', title: 'BO2 cashflows', description: 'Денежные потоки', required: false },
]

function validFile(file: File) {
  return /\.(csv|xlsx)$/i.test(file.name)
}

function FileSlot({ slot, file, error, onFile, onRemove }: { slot: Slot; file?: File; error?: string; onFile: (file: File) => void; onRemove: () => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const onDrop = (event: DragEvent) => {
    event.preventDefault()
    setDragging(false)
    const dropped = event.dataTransfer.files[0]
    if (dropped) onFile(dropped)
  }
  return <div className={`file-slot ${dragging ? 'file-slot--dragging' : ''} ${file ? 'file-slot--filled' : ''} ${error ? 'file-slot--error' : ''}`} onDragOver={(event) => { event.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={onDrop}>
    <div className="file-slot__top">
      <div><strong>{slot.title}</strong><span className={`requirement ${slot.required ? 'requirement--required' : ''}`}>{slot.required ? 'Обязательно' : 'Необязательно'}</span></div>
      {file && <button className="icon-button" type="button" aria-label={`Убрать ${file.name}`} onClick={onRemove}><Icon name="close" /></button>}
    </div>
    {file ? <div className="file-slot__file"><Icon name="check" /><div><span title={file.name}>{file.name}</span><small>{file.name.split('.').pop()?.toUpperCase()} · {formatFileSize(file.size)}</small></div></div> : <>
      <p>{slot.description}</p>
      <button className="button button--tertiary button--small" type="button" onClick={() => input.current?.click()}>Выбрать файл</button>
      <small>CSV или XLSX · можно перетащить</small>
    </>}
    {error && <p className="field-error" role="alert">{error}</p>}
    <input ref={input} className="visually-hidden" type="file" aria-label={`Файл ${slot.dataset}`} accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={(event) => { const selected = event.target.files?.[0]; if (selected) onFile(selected); event.currentTarget.value = '' }} />
  </div>
}

export function ImportForm({ pending, onSubmit }: { pending: boolean; onSubmit: (files: UploadFiles) => Promise<void> | void }) {
  const [files, setFiles] = useState<Partial<Record<Dataset, File>>>({})
  const [errors, setErrors] = useState<Partial<Record<Dataset, string>>>({})
  const requiredReady = useMemo(() => ['fo1', 'fo2', 'bo1', 'bo2'].every((key) => files[key as Dataset]), [files])

  function setFile(dataset: Dataset, file: File) {
    if (!validFile(file)) {
      setErrors((value) => ({ ...value, [dataset]: 'Поддерживаются только файлы .csv и .xlsx' }))
      return
    }
    setErrors((value) => ({ ...value, [dataset]: undefined }))
    setFiles((value) => ({ ...value, [dataset]: file }))
  }

  return <form className="import-form" onSubmit={(event) => { event.preventDefault(); if (requiredReady && !pending) void onSubmit(files as UploadFiles) }}>
    <div className="file-grid">
      {slots.map((slot) => <FileSlot key={slot.dataset} slot={slot} file={files[slot.dataset]} error={errors[slot.dataset]} onFile={(file) => setFile(slot.dataset, file)} onRemove={() => setFiles((value) => ({ ...value, [slot.dataset]: undefined }))} />)}
    </div>
    <div className="submit-bar">
      <div><strong>{requiredReady ? 'Все обязательные файлы выбраны' : 'Нужно выбрать 4 обязательных файла'}</strong><small>Обработка начнётся на сервере после загрузки.</small></div>
      <button className="button button--primary" type="submit" disabled={!requiredReady || pending}>{pending ? <><span className="spinner spinner--light" /> Отправляем…</> : <><Icon name="upload" /> Загрузить и обработать</>}</button>
    </div>
  </form>
}
