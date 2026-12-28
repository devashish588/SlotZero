import type { RouteObject } from 'react-router'
import { CalendarPage } from '../features/doctor/CalendarPage'
import { SchedulePage } from '../features/doctor/SchedulePage'
import { DoctorHome } from '../features/doctor/DoctorHome'
import { LoginPage } from '../features/auth/LoginPage'
import { AppointmentPage } from '../features/patient/AppointmentPage'
import { AppointmentsPage } from '../features/patient/AppointmentsPage'
import { ReschedulePage } from '../features/patient/ReschedulePage'
import { DoctorBookingPage } from '../features/patient/DoctorBookingPage'
import { FindDoctorsPage } from '../features/patient/FindDoctorsPage'
import { PatientHome } from '../features/patient/PatientHome'
import { RegisterPage } from '../features/auth/RegisterPage'
import { AppLayout } from './Layout'
import { CrashPage } from './CrashPage'
import { NotFound } from './NotFound'
import { HomeRedirect, RequireRole } from './RequireRole'

export const appRoutes: RouteObject[] = [
  {
    errorElement: <CrashPage />,
    children: [
      { path: '/', element: <HomeRedirect /> },
      { path: '/login', element: <LoginPage /> },
      { path: '/register', element: <RegisterPage /> },
      {
        element: <RequireRole role="patient" />,
        children: [
          {
            element: <AppLayout />,
            children: [
              { path: '/patient', element: <PatientHome /> },
              { path: '/patient/doctors', element: <FindDoctorsPage /> },
              { path: '/patient/doctors/:id', element: <DoctorBookingPage /> },
              { path: '/patient/appointments', element: <AppointmentsPage /> },
              { path: '/patient/appointments/:id', element: <AppointmentPage /> },
              { path: '/patient/appointments/:id/reschedule', element: <ReschedulePage /> },
            ],
          },
        ],
      },
      {
        element: <RequireRole role="doctor" />,
        children: [
          {
            element: <AppLayout />,
            children: [
              { path: '/doctor', element: <DoctorHome /> },
              { path: '/doctor/calendar', element: <CalendarPage /> },
              { path: '/doctor/schedule', element: <SchedulePage /> },
            ],
          },
        ],
      },
      { path: '*', element: <NotFound /> },
    ],
  },
]
