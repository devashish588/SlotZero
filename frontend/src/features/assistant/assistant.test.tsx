import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { jsonResponse, meBody, renderApp } from '../../test/render'

const PROPOSAL = {
  kind: 'book',
  doctor_id: 7,
  doctor_name: 'Dr. Meera Sharma',
  doctor_timezone: 'Europe/London',
  appointment_id: null,
  start_at: '2027-01-12T10:00:00Z',
  end_at: '2027-01-12T10:30:00Z',
  current_start_at: null,
}
let available: boolean
let answer: () => Response
let sent: { path: string; body: Record<string, unknown> }[]
let actions: Record<string, () => Response>

beforeEach(() => {
  available = true
  sent = []
  answer = () =>
    jsonResponse(200, { conversation_id: 5, reply: 'Tuesday at 15:30 is open.', proposals: [PROPOSAL] })
  actions = { '/appointments': () => jsonResponse(201, { id: 42 }) }
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      const path = new URL(url, 'http://x').pathname.replace('/api/v1', '')
      if (init?.method === 'POST')
        sent.push({ path, body: init.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {} })
      const reply = () => {
        if (path === '/auth/me') return jsonResponse(200, meBody('patient'))
        if (path === '/assistant/status') return jsonResponse(200, { available })
        if (path === '/assistant/messages') return answer()
        if (path === '/notifications') return jsonResponse(200, { unread: 0, items: [] })
        if (init?.method === 'POST' && actions[path]) return actions[path]()
        return jsonResponse(200, [])
      }
      return Promise.resolve(reply())
    }),
  )
})
afterEach(() => vi.unstubAllGlobals())

async function ask(text = 'a GP on Tuesday') {
  const user = userEvent.setup()
  renderApp('/patient')
  await user.click(await screen.findByRole('button', { name: 'Ask SlotZero' }))
  await user.type(await screen.findByLabelText('Your message'), text)
  await user.click(screen.getByRole('button', { name: 'Send' }))
  return user
}

it('books only after the patient confirms the card', async () => {
  const user = await ask()
  const card = await screen.findByRole('group', { name: 'Book with Dr. Meera Sharma' })
  expect(card).toHaveTextContent('Tue 12 Jan, 15:30')
  expect(card).toHaveTextContent('Tue 12 Jan, 10:00 London')
  expect(sent.map((s) => s.path)).toEqual(['/assistant/messages'])
  await user.click(within(card).getByRole('button', { name: 'Confirm booking' }))
  expect(await within(card).findByText('Booked.')).toBeInTheDocument()
  expect(sent[1]?.path).toBe('/appointments')
  expect(sent[1]?.body).toMatchObject({ doctor_id: 7, start_at: PROPOSAL.start_at })
  expect(within(card).queryByRole('button', { name: 'Confirm booking' })).not.toBeInTheDocument()
})

it('shows the server reason when a confirmed time has gone', async () => {
  actions['/appointments'] = () =>
    jsonResponse(409, { error: { code: 'SLOT_TAKEN', message: 'Someone just booked that time.' } })
  const user = await ask()
  await user.click(await screen.findByRole('button', { name: 'Confirm booking' }))
  expect(await screen.findByText(/Someone just booked that time/)).toBeInTheDocument()
})

it.each([
  ['cancel', 'Cancel with Dr. Meera Sharma', 'Yes, cancel it', '/appointments/42/cancel', 'Cancelled.'],
  ['reschedule', 'Move with Dr. Meera Sharma', 'Move appointment', '/appointments/42/reschedule', 'Moved.'],
])('confirms a %s through the ordinary endpoint', async (kind, name, button, path, done) => {
  actions[path] = () => jsonResponse(200, { id: 42 })
  answer = () =>
    jsonResponse(200, {
      conversation_id: 5,
      reply: 'Please confirm.',
      proposals: [{ ...PROPOSAL, kind, appointment_id: 42, current_start_at: '2027-01-11T10:00:00Z' }],
    })
  const user = await ask()
  const card = await screen.findByRole('group', { name })
  await user.click(within(card).getByRole('button', { name: button }))
  expect(await within(card).findByText(done)).toBeInTheDocument()
  expect(sent[1]?.path).toBe(path)
})

it('keeps the conversation going and gives the text back after a failure', async () => {
  const user = await ask()
  await screen.findByText('Tuesday at 15:30 is open.')
  answer = () => jsonResponse(503, { error: { code: 'ASSISTANT_BUSY', message: 'The assistant is busy.' } })
  await user.type(screen.getByLabelText('Your message'), 'or Wednesday?')
  await user.click(screen.getByRole('button', { name: 'Send' }))
  expect(await screen.findByText('The assistant is busy.')).toBeInTheDocument()
  expect(screen.getByLabelText('Your message')).toHaveValue('or Wednesday?')
  expect(sent[1]?.body).toEqual({ conversation_id: 5, message: 'or Wednesday?' })
})

it('says who reads the messages', async () => {
  await ask()
  expect(screen.getByText(/processed by Claude, made by Anthropic/)).toBeInTheDocument()
})

it('is honest when no key is configured', async () => {
  available = false
  const user = userEvent.setup()
  renderApp('/patient')
  await user.click(await screen.findByRole('button', { name: 'Ask SlotZero' }))
  expect(await screen.findByText('Assistant unavailable')).toBeInTheDocument()
  await waitFor(() => expect(screen.queryByLabelText('Your message')).not.toBeInTheDocument())
})

it('can start a new chat', async () => {
  const user = await ask()
  await screen.findByText('Tuesday at 15:30 is open.')
  await user.click(screen.getByRole('button', { name: 'New chat' }))
  expect(screen.queryByText('Tuesday at 15:30 is open.')).not.toBeInTheDocument()
  await user.type(screen.getByLabelText('Your message'), 'hello')
  await user.click(screen.getByRole('button', { name: 'Send' }))
  await waitFor(() => expect(sent).toHaveLength(2))
  expect(sent[1]?.body).toEqual({ conversation_id: null, message: 'hello' })
})
