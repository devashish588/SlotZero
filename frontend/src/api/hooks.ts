import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { Appointment, AppointmentEvent, DoctorSummary, SlotsResponse } from './types'

export interface DoctorFilters {
  name: string
  specialization: string
  availableOn: string
}

export function useDoctors(filters: DoctorFilters) {
  const params = new URLSearchParams()
  if (filters.name.trim()) params.set('name', filters.name.trim())
  if (filters.specialization.trim()) params.set('specialization', filters.specialization.trim())
  if (filters.availableOn) params.set('available_on', filters.availableOn)
  const query = params.toString()
  return useQuery({
    queryKey: ['doctors', query],
    queryFn: ({ signal }) => apiFetch<DoctorSummary[]>(`/doctors${query ? `?${query}` : ''}`, { signal }),
    placeholderData: (previous) => previous,
  })
}

export function useDoctor(id: number) {
  return useQuery({
    queryKey: ['doctor', id],
    queryFn: ({ signal }) => apiFetch<DoctorSummary>(`/doctors/${id}`, { signal }),
  })
}

/** Live slots: refetched every 5 s while the tab is visible, so taken times disappear. */
export function useSlots(doctorId: number, date: string, excludeId?: number) {
  const params = new URLSearchParams({ date })
  if (excludeId !== undefined) params.set('exclude_appointment_id', String(excludeId))
  return useQuery({
    queryKey: ['slots', doctorId, date, excludeId ?? null],
    queryFn: ({ signal }) => apiFetch<SlotsResponse>(`/doctors/${doctorId}/slots?${params}`, { signal }),
    refetchInterval: 5000,
  })
}

export function useAppointments(when: 'upcoming' | 'past') {
  return useQuery({
    queryKey: ['appointments', when],
    queryFn: ({ signal }) => apiFetch<Appointment[]>(`/appointments?when=${when}`, { signal }),
  })
}

export function useAppointment(id: number) {
  return useQuery({
    queryKey: ['appointments', id],
    queryFn: ({ signal }) => apiFetch<Appointment>(`/appointments/${id}`, { signal }),
  })
}

export function useHistory(id: number) {
  return useQuery({
    queryKey: ['appointments', id, 'history'],
    queryFn: ({ signal }) => apiFetch<AppointmentEvent[]>(`/appointments/${id}/history`, { signal }),
  })
}

/** Any booking change, successful or refused, means our view of the calendar may be stale. */
function useRefreshBookings() {
  const queryClient = useQueryClient()
  return () => {
    for (const key of ['slots', 'appointments', 'doctors']) {
      void queryClient.invalidateQueries({ queryKey: [key] })
    }
  }
}

export interface BookInput {
  doctorId: number
  startAt: string
  idempotencyKey: string
}

export function useBook() {
  const refresh = useRefreshBookings()
  return useMutation({
    mutationFn: (input: BookInput) =>
      apiFetch<Appointment>('/appointments', {
        method: 'POST',
        body: {
          doctor_id: input.doctorId,
          start_at: input.startAt,
          idempotency_key: input.idempotencyKey,
        },
      }),
    onSettled: refresh,
  })
}

export function useCancel(id: number) {
  const refresh = useRefreshBookings()
  return useMutation({
    mutationFn: () => apiFetch<Appointment>(`/appointments/${id}/cancel`, { method: 'POST' }),
    onSettled: refresh,
  })
}

export function useReschedule(id: number) {
  const refresh = useRefreshBookings()
  return useMutation({
    mutationFn: (startAt: string) =>
      apiFetch<Appointment>(`/appointments/${id}/reschedule`, {
        method: 'POST',
        body: { start_at: startAt },
      }),
    onSettled: refresh,
  })
}
