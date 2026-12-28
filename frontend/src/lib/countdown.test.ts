import { expect, it } from 'vitest'
import { countdown } from './countdown'

const now = Date.parse('2027-01-11T08:00:00Z')
const cases: [string, string][] = [
  ['2027-01-13T12:30:00Z', 'in 2 days, 4 h'],
  ['2027-01-12T08:00:00Z', 'in 1 day'],
  ['2027-01-11T11:20:00Z', 'in 3 h 20 min'],
  ['2027-01-11T09:00:00Z', 'in 1 h'],
  ['2027-01-11T08:12:30Z', 'in 13 min'],
  ['2027-01-11T08:00:00Z', 'now'],
  ['2027-01-11T07:50:00Z', 'now'],
]
it.each(cases)('%s is %s', (iso, text) => expect(countdown(iso, now)).toBe(text))

it('counts real elapsed time across a clock change', () => {
  // London goes forward on 28 March 2027: 23 hours from noon to noon.
  expect(countdown('2027-03-28T11:00:00Z', Date.parse('2027-03-27T12:00:00Z'))).toBe('in 23 h')
})
