/** Real time left until an instant, in the two largest useful units. */
export function countdown(iso: string, now: number): string {
  const minutes = Math.ceil((Date.parse(iso) - now) / 60_000)
  if (minutes <= 0) return 'now'
  const days = Math.floor(minutes / 1440)
  const hours = Math.floor((minutes % 1440) / 60)
  const rest = minutes % 60
  if (days > 0) return `in ${days} ${days === 1 ? 'day' : 'days'}${hours ? `, ${hours} h` : ''}`
  if (hours > 0) return `in ${hours} h${rest ? ` ${rest} min` : ''}`
  return `in ${rest} min`
}
