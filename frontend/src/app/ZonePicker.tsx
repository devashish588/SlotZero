import { useState } from 'react'
import { ZONES, type Zone } from '../api/types'
import { useToast } from '../components/toast-context'
import { useAuth } from './auth-context'

/** Changes how times are shown. Appointments themselves never move. */
export function ZonePicker({ zone }: { zone: string }) {
  const { setTimezone } = useAuth()
  const showToast = useToast()
  const [busy, setBusy] = useState(false)

  const change = async (next: Zone) => {
    setBusy(true)
    try {
      await setTimezone(next)
      showToast(`Times now show in ${next}. Your appointments haven't moved.`)
    } catch (error) {
      showToast(error instanceof Error ? error.message : 'Could not change your time zone.', 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <select
      className="timezone-chip"
      aria-label="Your time zone"
      value={zone}
      disabled={busy}
      onChange={(e) => void change(e.target.value as Zone)}
    >
      {ZONES.map((z) => (
        <option key={z}>{z}</option>
      ))}
    </select>
  )
}
