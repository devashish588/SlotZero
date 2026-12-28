import { Navigate, Outlet, useLocation } from 'react-router'
import type { Role } from '../api/types'
import { ErrorState, PageLoader } from '../components/States'
import { useAuth } from './auth-context'
import { homeFor } from './homeFor'

export function RequireRole({ role }: { role: Role }) {
  const { me, loading, error, retry } = useAuth()
  const location = useLocation()
  if (loading) return <PageLoader />
  if (error) return <SignInUnknown message={error.message} onRetry={retry} />
  if (!me) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (me.user.role !== role) return <Navigate to={homeFor(me.user.role)} replace />
  return <Outlet key={me.user.id} /> // a different person starts from fresh pages
}

export function HomeRedirect() {
  const { me, loading, error, retry } = useAuth()
  if (loading) return <PageLoader />
  if (error) return <SignInUnknown message={error.message} onRetry={retry} />
  return <Navigate to={me ? homeFor(me.user.role) : '/login'} replace />
}

/** We couldn't find out who is signed in. That isn't the same as being signed out. */
function SignInUnknown({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <main className="center-page">
      <ErrorState message={message} onRetry={onRetry} />
    </main>
  )
}
