export function homeFor(role: string): string {
  return role === 'doctor' ? '/doctor' : '/patient'
}
