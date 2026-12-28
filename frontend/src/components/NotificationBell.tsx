import { useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router'
import { useMarkRead, useNotifications } from '../api/hooks'
import type { AppNotification } from '../api/types'
import { dayInZone, formatInZone } from '../lib/time'
import { ErrorState } from './States'

function sentence(n: AppNotification, zone: string, doctor: boolean): string {
  const at = (iso: string | null) => (iso ? formatInZone(iso, zone, 'datetime') : '')
  const whose = doctor ? 'their' : 'your'
  if (n.action === 'booked') return `${n.actor_name} booked ${at(n.new_start_at)}`
  if (n.action === 'cancelled') return `${n.actor_name} cancelled ${whose} appointment on ${at(n.old_start_at)}`
  return `${n.actor_name} moved ${whose} appointment to ${at(n.new_start_at)}`
}

export function NotificationBell({ role, zone }: { role: string; zone: string }) {
  const [open, setOpen] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const bell = useRef<HTMLButtonElement>(null)
  const inbox = useNotifications()
  const markRead = useMarkRead()
  const queryClient = useQueryClient()
  const unread = inbox.data?.unread ?? 0
  const newest = inbox.data?.items[0]?.id

  // Something changed on the other side: refresh the lists and calendar behind the bell.
  useEffect(() => {
    if (newest === undefined) return
    for (const key of ['appointments', 'calendar']) void queryClient.invalidateQueries({ queryKey: [key] })
  }, [newest, queryClient])

  useEffect(() => {
    if (!open) return
    const outside = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false)
    }
    const escape = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      setOpen(false)
      bell.current?.focus()
    }
    document.addEventListener('pointerdown', outside)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('pointerdown', outside)
      document.removeEventListener('keydown', escape)
    }
  }, [open])

  const target = (n: AppNotification) =>
    role === 'doctor'
      ? `/doctor/calendar?week=${dayInZone(n.new_start_at ?? n.old_start_at ?? n.created_at, zone)}&open=${n.appointment_id}`
      : `/patient/appointments/${n.appointment_id}`

  return (
    <div className="bell" ref={root}>
      <button
        ref={bell}
        type="button"
        className="bell-button"
        aria-expanded={open}
        aria-label={unread ? `Notifications, ${unread} unread` : 'Notifications'}
        onClick={() => setOpen((value) => !value)}
      >
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M6 9a6 6 0 0 1 12 0c0 6 2.5 7 2.5 7h-17S6 15 6 9" />
          <path d="M10 20a2.2 2.2 0 0 0 4 0" />
        </svg>
        {unread > 0 && <span className="bell-count">{unread > 99 ? '99+' : unread}</span>}
      </button>
      {open && (
        <section className="bell-panel" aria-label="Notifications">
          <div className="bell-head">
            <h2>Notifications</h2>
            {unread > 0 && (
              <button type="button" className="button outline small" onClick={() => markRead.mutate(null)}>
                Mark all read
              </button>
            )}
          </div>
          {inbox.isError ? (
            <ErrorState message={inbox.error.message} onRetry={() => void inbox.refetch()} />
          ) : !inbox.data?.items.length ? (
            <p className="muted">{inbox.isPending ? 'Loading…' : 'Nothing yet. Changes to appointments show up here.'}</p>
          ) : (
            <ul>
              {inbox.data.items.map((n) => (
                <li key={n.id} className={n.read ? undefined : 'unread'}>
                  <Link
                    to={target(n)}
                    onClick={() => {
                      if (!n.read) markRead.mutate([n.id])
                      setOpen(false)
                    }}
                  >
                    {sentence(n, zone, role === 'doctor')}
                  </Link>
                  {n.reason && <span>Reason: {n.reason}</span>}
                  <small>{formatInZone(n.created_at, zone, 'datetime')}</small>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  )
}
