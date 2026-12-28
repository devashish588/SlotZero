import { useEffect, useId, useRef, useState } from 'react'
import { useDoctorCancel, useDoctorMove, useMoveSlots } from '../../api/hooks'
import { MAX_DAYS_AHEAD, type Appointment } from '../../api/types'
import { HistoryList } from '../../components/HistoryList'
import { ErrorState } from '../../components/States'
import { useToast } from '../../components/toast-context'
import { addDays, dayInZone, formatInZone, minutesBetween, todayIn, zoneCity } from '../../lib/time'

const MIN_REASON = 3

interface Props {
  appointment: Appointment
  zone: string
  onClose: () => void
}

/** Details of one booking, with cancel and move. Both need a reason, which the patient sees. */
export function AppointmentPanel({ appointment: a, zone, onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const [mode, setMode] = useState<'view' | 'cancel' | 'move'>('view')
  const [reason, setReason] = useState('')
  const [date, setDate] = useState(dayInZone(a.start_at, zone))
  const [startAt, setStartAt] = useState('')
  const cancel = useDoctorCancel(a.id)
  const move = useDoctorMove(a.id)
  const showToast = useToast()
  const [now] = useState(() => Date.now())
  const busy = cancel.isPending || move.isPending
  const error = mode === 'cancel' ? cancel.error : move.error
  const reasonOk = reason.trim().length >= MIN_REASON

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
    return () => dialog?.close()
  }, [])

  const submit = async () => {
    try {
      if (mode === 'cancel') await cancel.mutateAsync(reason.trim())
      else await move.mutateAsync({ startAt, reason: reason.trim() })
      showToast(mode === 'cancel' ? 'Booking cancelled.' : 'Booking moved.')
      onClose()
    } catch {
      setStartAt('') // the message below says why; a taken time must be chosen again
    }
  }

  return (
    <dialog
      ref={ref}
      className="dialog"
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        if (!busy) onClose()
      }}
    >
      <h2 id={titleId}>{a.patient.full_name}</h2>
      <div className="time-pair">
        <strong>{formatInZone(a.start_at, zone, 'datetime')}</strong>
        <span>
          Your time · {zone} · {minutesBetween(a.start_at, a.end_at)} minutes
        </span>
        <small>
          Patient's time: {formatInZone(a.start_at, a.patient.timezone, 'datetime')} {zoneCity(a.patient.timezone)}
        </small>
      </div>
      {mode === 'view' && <HistoryList appointmentId={a.id} zone={zone} />}
      {mode === 'move' && (
        <MoveTimes appointment={a} zone={zone} date={date} onDate={setDate} value={startAt} onChange={setStartAt} />
      )}
      {mode !== 'view' && (
        <label className="reason">
          Reason (the patient sees this)
          <textarea rows={2} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
      )}
      {error && <ErrorState message={`${error.message} The booking is unchanged.`} />}
      <div className="dialog-actions">
        {mode === 'view' ? (
          <>
            <button type="button" className="button outline" onClick={onClose}>
              Close
            </button>
            {Date.parse(a.start_at) > now && (
              <>
                <button type="button" className="button danger" onClick={() => setMode('cancel')}>
                  Cancel booking
                </button>
                <button type="button" className="button primary" onClick={() => setMode('move')}>
                  Move booking
                </button>
              </>
            )}
          </>
        ) : (
          <>
            <button type="button" className="button outline" disabled={busy} onClick={() => setMode('view')}>
              Back
            </button>
            <button
              type="button"
              className={`button ${mode === 'cancel' ? 'danger' : 'primary'}`}
              disabled={busy || !reasonOk || (mode === 'move' && !startAt)}
              onClick={() => void submit()}
            >
              {busy ? 'Working…' : mode === 'cancel' ? 'Cancel and tell the patient' : 'Move and tell the patient'}
            </button>
          </>
        )}
      </div>
    </dialog>
  )
}

function MoveTimes({
  appointment,
  zone,
  date,
  onDate,
  value,
  onChange,
}: {
  appointment: Appointment
  zone: string
  date: string
  onDate: (date: string) => void
  value: string
  onChange: (startAt: string) => void
}) {
  const slots = useMoveSlots(appointment.id, date)
  const open = (slots.data?.slots ?? []).filter((s) => s.start_at !== appointment.start_at)
  return (
    <div className="filter-bar">
      <label>
        New date
        <input
          type="date"
          min={todayIn(zone)}
          max={addDays(todayIn(zone), MAX_DAYS_AHEAD)}
          value={date}
          onChange={(e) => {
            if (!e.target.value) return
            onChange('')
            onDate(e.target.value)
          }}
        />
      </label>
      <label>
        New time
        <select value={value} disabled={slots.isPending || open.length === 0} onChange={(e) => onChange(e.target.value)}>
          <option value="">{slots.isPending ? 'Loading…' : open.length ? 'Choose' : 'No open times'}</option>
          {open.map((s) => (
            <option key={s.start_at} value={s.start_at}>
              {formatInZone(s.start_at, zone, 'time')}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}
