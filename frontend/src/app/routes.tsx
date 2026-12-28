import type { RouteObject } from 'react-router'
import { DoctorHome } from '../features/doctor/DoctorHome'
import { LoginPage } from '../features/auth/LoginPage'
import { PatientHome } from '../features/patient/PatientHome'
import { RegisterPage } from '../features/auth/RegisterPage'
import { AppLayout } from './Layout'
import { NotFound } from './NotFound'
import { HomeRedirect, RequireRole } from './RequireRole'

export const appRoutes: RouteObject[] = [
  { path: '/', element: <HomeRedirect /> },
  { path: '/login', element: <LoginPage /> },
  { path: '/register', element: <RegisterPage /> },
  {
    element: <RequireRole role="patient" />,
    children: [{ element: <AppLayout />, children: [{ path: '/patient', element: <PatientHome /> }] }],
  },
  {
    element: <RequireRole role="doctor" />,
    children: [{ element: <AppLayout />, children: [{ path: '/doctor', element: <DoctorHome /> }] }],
  },
  { path: '*', element: <NotFound /> },
]
