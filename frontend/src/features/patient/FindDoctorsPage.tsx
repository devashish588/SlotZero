import { useDeferredValue, useState } from 'react'
import { Link } from 'react-router'
import { useDoctors } from '../../api/hooks'
import { MAX_DAYS_AHEAD } from '../../api/types'
import { useAuth } from '../../app/auth-context'
import { EmptyState, ErrorState } from '../../components/States'
import { addDays, dayInZone, formatInZone, todayIn, zoneCity } from '../../lib/time'

const EMPTY = { name: '', specialization: '', availableOn: '' }

export function FindDoctorsPage() {
  const zone = useAuth().me?.user.timezone ?? 'UTC'
  const [filters, setFilters] = useState(EMPTY)
  const doctors = useDoctors(useDeferredValue(filters))
  const today = todayIn(zone)
  const filtering = Object.values(filters).some(Boolean)
  const set = (field: keyof typeof EMPTY) => (value: string) => setFilters((f) => ({ ...f, [field]: value }))

  return (
    <>
      <section className="welcome-row">
        <div>
          <h1>Find a doctor</h1>
          <p className="muted">Availability is shown in your zone, {zone}.</p>
        </div>
      </section>
      <form className="filter-bar" role="search" onSubmit={(e) => e.preventDefault()}>
        <label>
          Name
          <input value={filters.name} maxLength={80} onChange={(e) => set('name')(e.target.value)} />
        </label>
        <label>
          Specialization
          <input
            value={filters.specialization}
            maxLength={80}
            onChange={(e) => set('specialization')(e.target.value)}
          />
        </label>
        <label>
          Available on
          <input
            type="date"
            min={today}
            max={addDays(today, MAX_DAYS_AHEAD)}
            value={filters.availableOn}
            onChange={(e) => set('availableOn')(e.target.value)}
          />
        </label>
        {filtering && (
          <button type="button" className="button outline small" onClick={() => setFilters(EMPTY)}>
            Clear
          </button>
        )}
      </form>
      {doctors.isPending ? (
        <div className="doctor-grid" role="status" aria-label="Loading doctors">
          {Array.from({ length: 6 }, (_, i) => (
            <span key={i} className="skeleton doctor-skeleton" />
          ))}
        </div>
      ) : doctors.isError ? (
        <ErrorState message={doctors.error.message} onRetry={() => void doctors.refetch()} />
      ) : doctors.data.length === 0 ? (
        <EmptyState title={filtering ? 'No doctors match your search' : 'No doctors yet'}>
          <p>{filtering ? 'Try another name, specialization or date.' : 'Please check back later.'}</p>
        </EmptyState>
      ) : (
        <ul className="doctor-grid">
          {doctors.data.map((d) => {
            const day = filters.availableOn || (d.next_available ? dayInZone(d.next_available, zone) : today)
            return (
              <li key={d.id} className="card doctor-card">
                <h2>{d.full_name}</h2>
                <p className="specialty">{d.specialization}</p>
                <p className="muted">{d.bio}</p>
                <p className="doctor-meta">
                  {d.consultation_minutes} min · {zoneCity(d.timezone)}
                </p>
                <div className="doctor-card-foot">
                  <div>
                    <small>{d.available_count === null ? 'Next available' : 'Open that day'}</small>
                    <strong>
                      {d.available_count !== null
                        ? `${d.available_count} ${d.available_count === 1 ? 'time' : 'times'}`
                        : d.next_available
                          ? formatInZone(d.next_available, zone, 'datetime')
                          : 'None in the next 2 weeks'}
                    </strong>
                  </div>
                  <Link
                    className="button primary small"
                    to={`/patient/doctors/${d.id}?date=${day}`}
                    aria-label={`See times for ${d.full_name}`}
                  >
                    See times
                  </Link>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </>
  )
}
