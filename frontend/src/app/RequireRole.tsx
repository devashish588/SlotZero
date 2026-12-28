import { Navigate, Outlet, useLocation } from 'react-router'
import type { Role } from '../api/types'
import { ErrorState, PageLoader } from '../components/States'
import { useAuth } from './auth-context'
import { homeFor } from './homeFor'

export function RequireRole({ role }: { role: Role }) {
  const { me, loading, error, retry } = useAuth()
  const location = useLocation()
  if (loading) return <PageLoader />
  if (error)
    return (
      <main className="center-page">
        <ErrorState message={error.message} onRetry={retry} />
      </main>
    )
  if (!me) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (me.user.role !== role) return <Navigate to={homeFor(me.user.role)} replace />
  return <Outlet />
}

export function HomeRedirect() {
  const { me, loading } = useAuth()
  if (loading) return <PageLoader />
  return <Navigate to={me ? homeFor(me.user.role) : '/login'} replace />
}
