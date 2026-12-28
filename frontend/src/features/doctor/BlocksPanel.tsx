import { useState, type FormEvent } from 'react'
import { useAddBlock, useBlocks, useDeleteBlock } from '../../api/hooks'
import { ErrorState, PageLoader } from '../../components/States'
import { useToast } from '../../components/toast-context'
import { formatInZone } from '../../lib/time'
import { ConflictNotice } from './ConflictNotice'

const EMPTY = { start_local: '', end_local: '', label: '' }

export function BlocksPanel({ zone }: { zone: string }) {
  const blocks = useBlocks()
  const add = useAddBlock()
  const remove = useDeleteBlock()
  const showToast = useToast()
  const [form, setForm] = useState(EMPTY)
  const incomplete = !form.start_local || !form.end_local
  const backwards = !incomplete && form.end_local <= form.start_local

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    try {
      await add.mutateAsync(form)
      setForm(EMPTY)
      showToast('Time blocked.')
    } catch {
      // Shown below, with any bookings in the way.
    }
  }

  return (
    <section className="card">
      <h2>Time off</h2>
      <p className="muted">Block a break, a holiday or several days. Patients can't book blocked time.</p>
      {add.error && <ConflictNotice error={add.error} zone={zone} />}
      <form className="filter-bar block-form" onSubmit={(e) => void submit(e)}>
        {(['start_local', 'end_local'] as const).map((field) => (
          <label key={field}>
            {field === 'start_local' ? 'From' : 'Until'}
            <input
              type="datetime-local"
              value={form[field]}
              onChange={(e) => setForm((f) => ({ ...f, [field]: e.target.value }))}
            />
          </label>
        ))}
        <label>
          Label (optional)
          <input
            value={form.label}
            maxLength={80}
            onChange={(e) => setForm((f) => ({ ...f, label: e.target.value }))}
          />
        </label>
        <button className="button primary" disabled={incomplete || backwards || add.isPending}>
          {add.isPending ? 'Blocking…' : 'Block time'}
        </button>
      </form>
      {backwards && <p className="field-error">Blocked time must end after it starts.</p>}
      {blocks.isPending ? (
        <PageLoader label="Loading time off…" />
      ) : blocks.isError ? (
        <ErrorState message={blocks.error.message} onRetry={() => void blocks.refetch()} />
      ) : blocks.data.length === 0 ? (
        <p className="muted">No upcoming time off.</p>
      ) : (
        <ul className="appointment-list">
          {blocks.data.map((b) => (
            <li key={b.id} className="appointment-row">
              <span>
                <strong>{b.label}</strong>
                <small>
                  {formatInZone(b.start_at, zone, 'datetime')} to {formatInZone(b.end_at, zone, 'datetime')}
                </small>
              </span>
              <button
                type="button"
                className="button outline small"
                aria-label={`Remove ${b.label}`}
                disabled={remove.isPending}
                onClick={() =>
                  remove.mutate(b.id, {
                    onSuccess: () => showToast('Time off removed.'),
                    onError: (error) => showToast(error.message, 'error'),
                  })
                }
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
