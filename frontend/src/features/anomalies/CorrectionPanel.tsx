import { useState } from 'react'
import type { Anomaly, CorrectionCommand } from '../../api/contracts'
import { ApiError, readableError } from '../../api/errors'
import { useCorrection } from '../../api/queries'
import { Icon } from '../../components/Icon'

type Action = CorrectionCommand['action']
const uuidPattern = '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'

const actionLabels: Record<Action, string> = {
  set_parent: 'Изменить родителя',
  edit_fields: 'Исправить поле',
  reject_candidate: 'Отклонить кандидата',
}

function commandDescription(command: CorrectionCommand) {
  if (command.action === 'set_parent') return `Перенести строку ${command.source_row_id} к родителю ${command.parent_row_id}. Связанные дочерние записи останутся с переносимой BO-строкой.`
  if (command.action === 'reject_candidate') return `Исключить кандидата ${command.candidate_row_id} для строки ${command.source_row_id}. Это действие само по себе не закрывает аномалию.`
  return `Изменить нормализованное поле ${Object.keys(command.fields)[0]} у строки ${command.source_row_id}. Исходное raw-значение не изменится.`
}

export function CorrectionPanel({ runId, anomaly, revision, onConflictRefresh }: { runId: string; anomaly: Anomaly; revision: number; onConflictRefresh: () => void }) {
  const [action, setAction] = useState<Action>('set_parent')
  const [sourceRow, setSourceRow] = useState(anomaly.row_ids[0] || '')
  const [targetRow, setTargetRow] = useState(anomaly.candidates?.[0]?.row_id || '')
  const [manualParent, setManualParent] = useState('')
  const [field, setField] = useState<'counterparty_inn' | 'amount'>('counterparty_inn')
  const [value, setValue] = useState('')
  const [reason, setReason] = useState('')
  const [pendingCommand, setPendingCommand] = useState<CorrectionCommand | null>(null)
  const [successRevision, setSuccessRevision] = useState<number | null>(null)
  const mutation = useCorrection(runId, anomaly.id)
  const conflict = mutation.error instanceof ApiError && mutation.error.status === 409

  function prepare(event: React.FormEvent) {
    event.preventDefault()
    if (!sourceRow || !reason.trim()) return
    const parent = manualParent.trim() || targetRow
    if (action === 'set_parent' && new RegExp(`^${uuidPattern}$`).test(parent)) setPendingCommand({ action, source_row_id: sourceRow, parent_row_id: parent, expected_revision: revision, reason: reason.trim() })
    if (action === 'reject_candidate' && targetRow) setPendingCommand({ action, source_row_id: sourceRow, candidate_row_id: targetRow, expected_revision: revision, reason: reason.trim() })
    if (action === 'edit_fields' && value.trim()) setPendingCommand({ action, source_row_id: sourceRow, fields: { [field]: value.trim() }, expected_revision: revision, reason: reason.trim() })
  }

  async function confirm() {
    if (!pendingCommand) return
    try {
      const result = await mutation.mutateAsync(pendingCommand)
      setSuccessRevision(result.revision)
      setPendingCommand(null)
      setReason('')
    } catch {
      setPendingCommand(null)
    }
  }

  if (anomaly.status === 'resolved') return <section className="resolved-note"><Icon name="check" /><div><strong>Аномалия закрыта</strong><p>Новые команды для закрытой аномалии недоступны. История решения сохранена ниже.</p></div></section>

  return <section className="correction-panel">
    <div className="section-heading"><div><h2>Ручное решение</h2><p>Команда отправляется серверу с ревизией {revision}. Локально данные не изменяются.</p></div></div>
    {successRevision !== null && <div className="inline-message inline-message--success" role="status"><Icon name="check" /><span>Сервер подтвердил правку. Новая ревизия: <strong>{successRevision}</strong>.</span></div>}
    {mutation.isError && <div className={`inline-message ${conflict ? 'inline-message--warning' : 'inline-message--error'}`} role="alert"><Icon name="alert" /><div><strong>{conflict ? 'Данные изменились' : 'Правка не сохранена'}</strong><p>{readableError(mutation.error).message}</p>{conflict && <button className="button button--secondary button--small" onClick={onConflictRefresh}><Icon name="refresh" />Обновить данные</button>}</div></div>}
    <div className="segmented" role="tablist">{(Object.keys(actionLabels) as Action[]).map((item) => <button key={item} type="button" role="tab" aria-selected={action === item} className={action === item ? 'active' : ''} onClick={() => { setAction(item); mutation.reset() }}>{actionLabels[item]}</button>)}</div>
    <form className="correction-form" onSubmit={prepare}>
      <label><span>Исходная строка</span><select required value={sourceRow} onChange={(event) => setSourceRow(event.target.value)}><option value="">Выберите строку</option>{anomaly.row_ids.map((rowId) => <option key={rowId} value={rowId}>{rowId}</option>)}</select></label>
      {action !== 'edit_fields' && <label><span>{action === 'set_parent' ? 'Новый родитель' : 'Кандидат'}</span><select required={action === 'reject_candidate' || !manualParent} disabled={action === 'set_parent' && Boolean(manualParent)} value={targetRow} onChange={(event) => setTargetRow(event.target.value)}><option value="">Выберите из кандидатов</option>{anomaly.candidates?.map((candidate) => <option key={candidate.row_id} value={candidate.row_id}>{candidate.row_id} · {candidate.rule_code}</option>)}</select><small>Показываются только кандидаты, опубликованные API.</small></label>}
      {action === 'set_parent' && <label><span>UUID родительской строки</span><input value={manualParent} pattern={uuidPattern} required={!targetRow} onChange={(event) => setManualParent(event.target.value.trim())} /><small>Введите UUID существующей строки, если нужного родителя нет среди кандидатов.</small></label>}
      {action === 'edit_fields' && <><label><span>Поле нормализованного представления</span><select value={field} onChange={(event) => setField(event.target.value as typeof field)}><option value="counterparty_inn">counterparty_inn</option><option value="amount">amount</option></select><small>Интерфейс ограничен полями, явно приведёнными в спецификации.</small></label><label><span>Новое значение</span><input required value={value} onChange={(event) => setValue(event.target.value)} placeholder={field === 'amount' ? '4076491.77' : '7700000165'} /></label></>}
      <label className="correction-form__reason"><span>Причина решения</span><textarea required minLength={5} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Опишите проверенное основание для решения" /><small>Причина попадёт в неизменяемую историю правок.</small></label>
      <button className="button button--primary" type="submit" disabled={mutation.isPending}>Проверить и подтвердить</button>
    </form>
    {pendingCommand && <div className="modal-backdrop" role="presentation"><section className="confirm-dialog" role="dialog" aria-modal="true" aria-labelledby="confirm-title"><div className="confirm-dialog__icon"><Icon name="alert" /></div><h2 id="confirm-title">Подтвердите команду</h2><p>{commandDescription(pendingCommand)}</p><dl><div><dt>Причина</dt><dd>{pendingCommand.reason}</dd></div><div><dt>Ожидаемая ревизия</dt><dd>{pendingCommand.expected_revision}</dd></div></dl><div className="confirm-dialog__actions"><button className="button button--secondary" type="button" onClick={() => setPendingCommand(null)}>Отмена</button><button className="button button--danger" type="button" onClick={() => void confirm()} disabled={mutation.isPending}>{mutation.isPending ? 'Сохраняем…' : 'Подтвердить'}</button></div></section></div>}
  </section>
}
