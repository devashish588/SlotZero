import type { components } from './schema'

export type Me = components['schemas']['MeResponse']
export type UserOut = components['schemas']['UserOut']
export type DoctorSummary = components['schemas']['DoctorSummary']
export type Slot = components['schemas']['SlotOut']
export type SlotsResponse = components['schemas']['SlotsResponse']
export type Appointment = components['schemas']['AppointmentOut']
export type AppointmentEvent = components['schemas']['EventOut']
export type HoursRange = components['schemas']['HoursRange']
export type DoctorSettings = components['schemas']['DoctorSettings']
export type Block = components['schemas']['BlockOut']
export type CalendarResponse = components['schemas']['CalendarResponse']
export type Conflict = components['schemas']['ConflictOut']
export type AppNotification = components['schemas']['NotificationOut']
export type NotificationsResponse = components['schemas']['NotificationsResponse']
export type ClockChange = components['schemas']['TransitionOut']
export type RaceResponse = components['schemas']['RaceResponse']
export type Proposal = components['schemas']['Proposal']
export type AssistantResponse = components['schemas']['AssistantResponse']
export type Role = 'patient' | 'doctor'

export const ZONES = ['Asia/Kolkata', 'Europe/London', 'America/New_York'] as const
export type Zone = (typeof ZONES)[number]

export const MAX_DAYS_AHEAD = 90 // keep in step with backend app/domain/policies.py
