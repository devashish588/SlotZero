export function StatusPill({ status }: { status: 'confirmed' | 'cancelled' }) {
  return <span className={`status-pill ${status}`}>{status === 'confirmed' ? 'Confirmed' : 'Cancelled'}</span>
}
