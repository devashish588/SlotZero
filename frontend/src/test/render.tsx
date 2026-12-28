import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { AuthProvider } from '../app/AuthProvider'
import { appRoutes } from '../app/routes'
import { ToastProvider } from '../components/Toast'

export function renderApp(path: string): ReturnType<typeof render> & { router: ReturnType<typeof createMemoryRouter>; client: QueryClient } {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] })
  const ui: ReactElement = (
    <QueryClientProvider client={client}>
      <AuthProvider>
        <ToastProvider>
          <RouterProvider router={router} />
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  )
  return { ...render(ui), router, client }
}

export function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } })
}

export function meBody(role: 'patient' | 'doctor', name = role === 'patient' ? 'Asha Verma' : 'Dr. Meera Sharma') {
  return {
    user: { id: 1, full_name: name, email: 'x@slotzero.demo', role, timezone: 'Asia/Kolkata', is_demo: false },
    csrf_token: 'csrf-1',
  }
}
