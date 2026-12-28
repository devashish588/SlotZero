import { EmptyState } from '../components/States'

/** Last resort for an unexpected error while showing a page. */
export function CrashPage() {
  return (
    <main className="center-page">
      <EmptyState icon="!" title="Something went wrong">
        <p>Your appointments are safe. Reload the page to try again.</p>
        <button type="button" className="button primary" onClick={() => window.location.assign('/')}>
          Reload
        </button>
      </EmptyState>
    </main>
  )
}
