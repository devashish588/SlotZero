/** A plain download link: the browser sends the session cookie and saves the .ics file. */
export function CalendarLink({ id }: { id: number }) {
  return (
    <a className="button outline" href={`/api/v1/appointments/${id}/calendar.ics`} download>
      Add to calendar
    </a>
  )
}
