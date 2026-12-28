import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { ApiError } from '../../api/client'
import { useBook, useDoctor } from '../../api/hooks'
import type { Slot } from '../../api/types'
import { useAuth } from '../../app/auth-context'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorState, PageLoader } from '../../components/States'
import { TimePair } from '../../components/TimePair'
import { useToast } from '../../components/toast-context'
import { isIsoDate, todayIn } from '../../lib/time'
import { RacePanel } from '../demo/RacePanel'
import { SlotPicker } from './SlotPicker'

const SLOT_GONE = ['SLOT_TAKEN', 'SLOT_UNAVAILABLE']

export function DoctorBookingPage() {
  const doctorId = Number(useParams().id)
  const user = useAuth().me?.user
  const zone = user?.timezone ?? 'UTC'
  const [params, setParams] = useSearchParams()
  const requested = params.get('date')
  const date = isIsoDate(requested) ? requested : todayIn(zone)
  const doctor = useDoctor(doctorId)
  const book = useBook()
  const navigate = useNavigate()
  const showToast = useToast()
  // The key is made once per confirmation and reused on retry, so a retry can't double-book.
  const [pending, setPending] = useState<{ slot: Slot; key: string } | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  if (doctor.isPending) return <PageLoader label="Loading doctor…" />
  if (doctor.isError) return <ErrorState message={doctor.error.message} onRetry={() => void doctor.refetch()} />
  const d = doctor.data

  const confirm = async () => {
    if (!pending || book.isPending) return
    try {
      const appointment = await book.mutateAsync({
        doctorId,
        startAt: pending.slot.start_at,
        idempotencyKey: pending.key,
      })
      showToast('Appointment confirmed.')
      navigate(`/patient/appointments/${appointment.id}`)
    } catch (error) {
      if (error instanceof ApiError && SLOT_GONE.includes(error.code)) {
        setPending(null)
        setNotice(
          error.code === 'SLOT_TAKEN'
            ? 'Someone just booked that time. Here are the remaining slots.'
            : error.message,
        )
      }
    }
  }

  return (
    <>
      <Link className="back-link" to="/patient/doctors">
        ← All doctors
      </Link>
      <section className="card doctor-header">
        <div>
          <h1>{d.full_name}</h1>
          <p className="specialty">{d.specialization}</p>
          <p className="muted">{d.bio}</p>
        </div>
        <dl className="facts">
          <div>
            <dt>Length</dt>
            <dd>{d.consultation_minutes} min</dd>
          </div>
          <div>
            <dt>Doctor's zone</dt>
            <dd>{d.timezone}</dd>
          </div>
        </dl>
      </section>
      <section className="card">
        <h2>Choose a time</h2>
        <p className="muted">
          Times are in your zone, {zone}. Taken times disappear on their own.
        </p>
        {notice && <ErrorState message={notice} />}
        <SlotPicker
          doctorId={doctorId}
          doctorZone={d.timezone}
          zone={zone}
          date={date}
          onDate={(next) => {
            setNotice(null)
            setParams({ date: next }, { replace: true })
          }}
          onPick={(slot) => {
            setNotice(null)
            book.reset()
            setPending({ slot, key: crypto.randomUUID() })
          }}
        />
      </section>
      {user?.is_demo && <RacePanel doctorId={doctorId} doctorName={d.full_name} zone={zone} />}
      {pending && (
        <ConfirmDialog
          title={`Book ${d.full_name}?`}
          confirmLabel="Confirm booking"
          busyLabel="Booking…"
          busy={book.isPending}
          error={book.error?.message}
          onConfirm={() => void confirm()}
          onClose={() => setPending(null)}
        >
          <TimePair
            iso={pending.slot.start_at}
            endIso={pending.slot.end_at}
            zone={zone}
            otherZone={d.timezone}
            otherLabel="Doctor's time"
          />
          <p className="muted">
            You can cancel or move it up to 2 hours before it starts.
          </p>
        </ConfirmDialog>
      )}
    </>
  )
}
