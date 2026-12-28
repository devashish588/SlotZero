import type { components } from './schema'

export type Me = components['schemas']['MeResponse']
export type UserOut = components['schemas']['UserOut']
export type Role = 'patient' | 'doctor'

export const ZONES = ['Asia/Kolkata', 'Europe/London', 'America/New_York'] as const
export type Zone = (typeof ZONES)[number]
