import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useAuth } from '../../app/auth-context'
import { homeFor } from '../../app/homeFor'
import { useToast } from '../../components/toast-context'
import { PEOPLE, type Persona } from './people'

/** See the other side of a booking without signing out. Demo only. */
export function PersonSwitcher() {
  const { me, enterDemo } = useAuth()
  const navigate = useNavigate()
  const showToast = useToast()
  const [busy, setBusy] = useState(false)
  if (!me?.user.is_demo) return null
  const current = PEOPLE.find((p) => p.name === me.user.full_name)?.key ?? ''

  const pick = async (persona: Persona) => {
    setBusy(true)
    try {
      const next = await enterDemo(persona)
      navigate(homeFor(next.user.role))
    } catch (error) {
      showToast(error instanceof Error ? error.message : 'Could not switch person.', 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <label className="switcher">
      Viewing the demo as
      <select value={current} disabled={busy} onChange={(e) => void pick(e.target.value as Persona)}>
        {PEOPLE.map((p) => (
          <option key={p.key} value={p.key}>
            {p.name}
          </option>
        ))}
      </select>
    </label>
  )
}
