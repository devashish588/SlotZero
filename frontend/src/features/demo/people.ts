export type Persona = 'asha' | 'sam' | 'meera' | 'alex'

export const PEOPLE: { key: Persona; name: string; about: string }[] = [
  { key: 'asha', name: 'Asha Verma', about: 'Patient in Kolkata' },
  { key: 'meera', name: 'Dr. Meera Sharma', about: 'Doctor in London' },
  { key: 'sam', name: 'Sam Taylor', about: 'Patient in New York' },
  { key: 'alex', name: 'Dr. Alex Morgan', about: 'Doctor in New York' },
]
