import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ApiError } from '../../api/client'
import { useAppointment, useReschedule } from '../../api/hooks'
import type { Slot } from '../../api/types'
import { useAuth } from '../../app/auth-context'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorState, PageLoader } from '../../components/States'
import { TimePair } from '../../components/TimePair'
import { useToast } from '../../components/toast-context'
import { dayInZone, formatInZone } from '../../lib/time'
import { SlotPicker } from './SlotPicker'

const SLOT_GONE = ['SLOT_TAKEN', 'SLOT_UNAVAILABLE']

export function ReschedulePage() {
  const id = Number(useParams().id)
  const zone = useAuth().me?.user.timezone ?? 'UTC'
  const appointment = useAppointment(id)
  const reschedule = useReschedule(id)
  const navigate = useNavigate()
  const showToast = useToast()
  const [chosenDate, setChosenDate] = useState<string | null>(null)
  const [slot, setSlot] = useState<Slot | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  if (appointment.isPending) return <PageLoader label="Loading appointment…" />
  if (appointment.isError)
    return <ErrorState message={appointment.error.message} onRetry={() => void appointment.refetch()} />
  const a = appointment.data
  const detail = `/patient/appointments/${id}`

  if (!a.can_change && !reschedule.isSuccess)
    return (
      <>
        <ErrorState message="This appointment can't be rescheduled any more." />
        <Link className="button outline" to={detail}>
          Back to the appointment
        </Link>
      </>
    )

  const confirm = async () => {
    if (!slot || reschedule.isPending) return
    try {
      await reschedule.mutateAsync(slot.start_at)
      showToast('Appointment moved.')
      navigate(detail)
    } catch (error) {
      if (error instanceof ApiError && SLOT_GONE.includes(error.code)) {
        setSlot(null)
        setNotice(
          error.code === 'SLOT_TAKEN'
            ? 'That time was just taken. Your original appointment is unchanged.'
            : `${error.message} Your original appointment is unchanged.`,
        )
      }
    }
  }

  return (
    <>
      <Link className="back-link" to={detail}>
        ← Back to the appointment
      </Link>
      <section className="card">
        <h1>Move your appointment</h1>
        <p className="muted">
          {a.doctor.full_name}, now {formatInZone(a.start_at, zone, 'datetime')} (your time). It stays booked
          until you confirm a new time.
        </p>
      </section>
      <section className="card">
        <h2>Choose a new time</h2>
        {notice && <ErrorState message={notice} />}
        <SlotPicker
          doctorId={a.doctor.id}
          doctorZone={a.doctor.timezone}
          zone={zone}
          date={chosenDate ?? dayInZone(a.start_at, zone)}
          excludeId={id}
          onDate={(date) => {
            setNotice(null)
            setChosenDate(date)
          }}
          onPick={(picked) => {
            setNotice(null)
            reschedule.reset()
            setSlot(picked)
          }}
        />
      </section>
      {slot && (
        <ConfirmDialog
          title="Move to this time?"
          confirmLabel="Move appointment"
          busyLabel="Moving…"
          busy={reschedule.isPending}
          error={reschedule.error?.message}
          onConfirm={() => void confirm()}
          onClose={() => setSlot(null)}
        >
          <TimePair iso={slot.start_at} endIso={slot.end_at} zone={zone} otherZone={a.doctor.timezone} otherLabel="Doctor's time" />
        </ConfirmDialog>
      )}
    </>
  )
}
