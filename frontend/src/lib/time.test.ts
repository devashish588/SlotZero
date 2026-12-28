import { describe, expect, it } from 'vitest'
import { addDays, dayInZone, formatInZone, todayIn, zoneCity } from './time'

const WINTER = '2027-01-18T10:00:00Z'

describe('formatInZone', () => {
  it('shows one instant in three zones (the brief cover example)', () => {
    expect(formatInZone(WINTER, 'Asia/Kolkata', 'datetime')).toBe('Mon 18 Jan, 15:30')
    expect(formatInZone(WINTER, 'Europe/London', 'datetime')).toBe('Mon 18 Jan, 10:00')
    expect(formatInZone(WINTER, 'America/New_York', 'datetime')).toBe('Mon 18 Jan, 05:00')
  })
  it('follows daylight saving in London and New York', () => {
    expect(formatInZone('2027-07-01T09:00:00Z', 'Europe/London', 'time')).toBe('10:00')
    expect(formatInZone('2027-03-13T14:00:00Z', 'America/New_York', 'time')).toBe('09:00')
    expect(formatInZone('2027-03-15T14:00:00Z', 'America/New_York', 'time')).toBe('10:00')
  })
  it('shows midnight as 00:00', () => {
    expect(formatInZone('2027-01-18T00:00:00Z', 'Europe/London', 'time')).toBe('00:00')
  })
})

describe('calendar helpers', () => {
  it('knows today in the given zone, not the browser zone', () => {
    const now = new Date('2027-01-11T20:00:00Z')
    expect(todayIn('Asia/Kolkata', now)).toBe('2027-01-12')
    expect(todayIn('America/New_York', now)).toBe('2027-01-11')
  })
  it('gives the local date of an instant', () => {
    expect(dayInZone('2027-01-11T20:00:00Z', 'Asia/Kolkata')).toBe('2027-01-12')
  })
  it('adds days across months and DST changes', () => {
    expect(addDays('2027-01-31', 1)).toBe('2027-02-01')
    expect(addDays('2027-03-28', 1)).toBe('2027-03-29')
    expect(addDays('2027-03-01', -1)).toBe('2027-02-28')
  })
  it('names zones by city', () => {
    expect(zoneCity('America/New_York')).toBe('New York')
  })
})
