import { Link } from 'react-router'

export function Brand({ light = false }: { light?: boolean }) {
  return (
    <Link className={`brand${light ? ' light' : ''}`} to="/" aria-label="SlotZero home">
      <span className="brand-mark" aria-hidden="true">
        S<span>0</span>
      </span>
      <span className="brand-name">
        slotzero<span className="brand-dot">.</span>
        <small>APPOINTMENTS, IN SYNC</small>
      </span>
    </Link>
  )
}
