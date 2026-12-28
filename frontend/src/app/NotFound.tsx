import { Link } from 'react-router'
import { DemoBanner } from '../components/DemoBanner'
import { EmptyState } from '../components/States'

export function NotFound() {
  return (
    <>
      <DemoBanner />
      <main className="center-page">
      <EmptyState icon="?" title="Page not found">
        <p>That page doesn't exist.</p>
        <Link className="button outline" to="/">
          Go home
        </Link>
      </EmptyState>
      </main>
    </>
  )
}
