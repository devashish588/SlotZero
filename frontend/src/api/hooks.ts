import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from './client'
import type {
  Appointment,
  AppointmentEvent,
  AssistantResponse,
  Block,
  ClockChange,
  CalendarResponse,
  DoctorSettings,
  DoctorSummary,
  NotificationsResponse,
  RaceResponse,
  SlotsResponse,
} from './types'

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
    refetchInterval: 15_000, // new and changed bookings appear without a reload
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
    for (const key of ['slots', 'appointments', 'doctors', 'calendar', 'blocks']) {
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

/** The bell. New activity also means our lists and calendar are out of date. */
export function useNotifications() {
  return useQuery({
    queryKey: ['notifications'],
    queryFn: ({ signal }) => apiFetch<NotificationsResponse>('/notifications', { signal }),
    refetchInterval: 15_000,
  })
}

export function useMarkRead() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (ids: number[] | null) =>
      apiFetch<void>('/notifications/read', { method: 'POST', body: { ids } }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  })
}

export function useClockChanges(zone: string, from: string, to: string) {
  return useQuery({
    queryKey: ['clock-changes', zone, from, to],
    queryFn: ({ signal }) =>
      apiFetch<ClockChange[]>(
        `/time/transitions?${new URLSearchParams({ zone, from, to })}`,
        { signal },
      ),
    staleTime: Infinity,
  })
}

/** Demo only: 20 simultaneous bookings for one slot. */
export function useRace() {
  const refresh = useRefreshBookings()
  return useMutation({
    mutationFn: (doctorId: number) =>
      apiFetch<RaceResponse>('/demo/race', { method: 'POST', body: { doctor_id: doctorId } }),
    onSettled: refresh,
  })
}

export function useAssistantStatus() {
  return useQuery({
    queryKey: ['assistant-status'],
    queryFn: ({ signal }) => apiFetch<{ available: boolean }>('/assistant/status', { signal }),
    staleTime: Infinity,
  })
}

export function useAskAssistant() {
  return useMutation({
    mutationFn: (body: { conversation_id: number | null; message: string }) =>
      apiFetch<AssistantResponse>('/assistant/messages', { method: 'POST', body }),
  })
}

// --- Doctor ---------------------------------------------------------------------------

export function useDoctorSettings() {
  return useQuery({
    queryKey: ['doctor-settings'],
    queryFn: ({ signal }) => apiFetch<DoctorSettings>('/doctor/settings', { signal }),
    refetchOnWindowFocus: false, // don't overwrite edits in progress
  })
}

export function useSaveSettings() {
  const queryClient = useQueryClient()
  const refresh = useRefreshBookings()
  return useMutation({
    mutationFn: (body: DoctorSettings) =>
      apiFetch<DoctorSettings>('/doctor/settings', { method: 'PUT', body }),
    onSuccess: (saved) => {
      queryClient.setQueryData(['doctor-settings'], saved)
      void queryClient.invalidateQueries({ queryKey: ['me'] }) // the zone may have changed
      refresh()
    },
  })
}

export function useBlocks() {
  return useQuery({
    queryKey: ['blocks'],
    queryFn: ({ signal }) => apiFetch<Block[]>('/doctor/blocks', { signal }),
  })
}

export function useAddBlock() {
  const refresh = useRefreshBookings()
  return useMutation({
    mutationFn: (body: { start_local: string; end_local: string; label: string }) =>
      apiFetch<Block>('/doctor/blocks', { method: 'POST', body }),
    onSuccess: refresh,
  })
}

export function useDeleteBlock() {
  const refresh = useRefreshBookings()
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/doctor/blocks/${id}`, { method: 'DELETE' }),
    onSettled: refresh,
  })
}

export function useCalendar(from: string, to: string) {
  return useQuery({
    queryKey: ['calendar', from, to],
    queryFn: ({ signal }) =>
      apiFetch<CalendarResponse>(`/doctor/calendar?from=${from}&to=${to}`, { signal }),
    refetchInterval: 15_000,
  })
}

export function useMoveSlots(appointmentId: number, date: string) {
  return useQuery({
    queryKey: ['slots', 'move', appointmentId, date],
    queryFn: ({ signal }) =>
      apiFetch<SlotsResponse>(`/doctor/appointments/${appointmentId}/slots?date=${date}`, { signal }),
    refetchInterval: 5000,
  })
}

export function useDoctorCancel(id: number) {
  const refresh = useRefreshBookings()
  return useMutation({
    mutationFn: (reason: string) =>
      apiFetch<Appointment>(`/doctor/appointments/${id}/cancel`, { method: 'POST', body: { reason } }),
    onSettled: refresh,
  })
}

export function useDoctorMove(id: number) {
  const refresh = useRefreshBookings()
  return useMutation({
    mutationFn: (input: { startAt: string; reason: string }) =>
      apiFetch<Appointment>(`/doctor/appointments/${id}/reschedule`, {
        method: 'POST',
        body: { start_at: input.startAt, reason: input.reason },
      }),
    onSettled: refresh,
  })
}
