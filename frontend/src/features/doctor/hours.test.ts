import { expect, it } from 'vitest'
import { fromDays, problems, toDays } from './hours'

it('round-trips API hours through the seven-day form', () => {
  const hours = [
    { weekday: 0, start: '09:00', end: '12:00' },
    { weekday: 0, start: '13:00', end: '17:00' },
    { weekday: 4, start: '10:00', end: '11:00' },
  ]
  const days = toDays(hours)
  expect(days).toHaveLength(7)
  expect(days[1]).toEqual([])
  expect(fromDays(days)).toEqual(hours)
})

it('flags end-before-start, overlaps and blanks, but allows touching ranges', () => {
  const days = toDays([])
  days[0] = [{ start: '12:00', end: '09:00' }]
  days[1] = [{ start: '11:00', end: '13:00' }, { start: '09:00', end: '12:00' }]
  days[2] = [{ start: '09:00', end: '12:00' }, { start: '12:00', end: '13:00' }]
  days[3] = [{ start: '', end: '10:00' }]
  expect(problems(days)).toEqual({
    0: 'Each range must end after it starts.',
    1: 'These ranges overlap.',
    3: 'Fill in both times.',
  })
})
