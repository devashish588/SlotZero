import { useState } from 'react'
import { useDoctorSettings, useSaveSettings } from '../../api/hooks'
import { ZONES, type DoctorSettings } from '../../api/types'
import { ErrorState, PageLoader } from '../../components/States'
import { useToast } from '../../components/toast-context'
import { BlocksPanel } from './BlocksPanel'
import { ConflictNotice } from './ConflictNotice'
import { HoursEditor } from './HoursEditor'
import { fromDays, problems, toDays } from './hours'

export function SchedulePage() {
  const settings = useDoctorSettings()
  if (settings.isPending) return <PageLoader label="Loading your schedule…" />
  if (settings.isError)
    return <ErrorState message={settings.error.message} onRetry={() => void settings.refetch()} />
  return (
    <>
      <section className="welcome-row">
        <div>
          <h1>Hours and time off</h1>
          <p className="muted">Patients can book open times inside these hours.</p>
        </div>
      </section>
      <SettingsForm initial={settings.data} />
      <BlocksPanel zone={settings.data.timezone} />
    </>
  )
}

function SettingsForm({ initial }: { initial: DoctorSettings }) {
  const [form, setForm] = useState(initial)
  const [days, setDays] = useState(() => toDays(initial.hours))
  const save = useSaveSettings()
  const showToast = useToast()
  const found = problems(days)

  const submit = async () => {
    try {
      await save.mutateAsync({ ...form, hours: fromDays(days) })
      showToast('Schedule saved.')
    } catch {
      // Shown above the button, with any bookings in the way.
    }
  }

  return (
    <section className="card">
      <h2>Weekly hours</h2>
      <div className="filter-bar">
        <label>
          Your time zone
          <select value={form.timezone} onChange={(e) => setForm((f) => ({ ...f, timezone: e.target.value }))}>
            {ZONES.map((zone) => (
              <option key={zone}>{zone}</option>
            ))}
          </select>
        </label>
        <label>
          Appointment length
          <select
            value={form.consultation_minutes}
            onChange={(e) =>
              setForm((f) => ({
                ...f,
                consultation_minutes: Number(e.target.value) as DoctorSettings['consultation_minutes'],
              }))
            }
          >
            {[15, 30, 60].map((minutes) => (
              <option key={minutes} value={minutes}>
                {minutes} minutes
              </option>
            ))}
          </select>
        </label>
      </div>
      <HoursEditor days={days} problems={found} onChange={setDays} />
      {save.error && <ConflictNotice error={save.error} zone={initial.timezone} />}
      <button
        type="button"
        className="button primary"
        disabled={Object.keys(found).length > 0 || save.isPending}
        onClick={() => void submit()}
      >
        {save.isPending ? 'Saving…' : 'Save schedule'}
      </button>
    </section>
  )
}
