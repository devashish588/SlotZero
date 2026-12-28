import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useAskAssistant, useAssistantStatus } from '../../api/hooks'
import type { Proposal } from '../../api/types'
import { EmptyState, PageLoader } from '../../components/States'
import { ProposalCard } from './ProposalCard'

interface Turn {
  who: 'you' | 'assistant'
  text: string
  proposals: Proposal[]
}
const EXAMPLES = ['A GP next Tuesday morning', "What's my next appointment?", 'Move it to Friday afternoon']

export function AssistantPanel({ zone }: { zone: string }) {
  const [open, setOpen] = useState(false)
  // The chat stays mounted while closed, so reopening keeps the conversation.
  const [started, setStarted] = useState(false)
  return (
    <>
      <button
        type="button"
        className="assistant-button"
        aria-expanded={open}
        onClick={() => {
          setStarted(true)
          setOpen((value) => !value)
        }}
      >
        {open ? 'Close chat' : 'Ask SlotZero'}
      </button>
      {started && (
        <section className="assistant" aria-label="Ask SlotZero" hidden={!open}>
          <Chat zone={zone} open={open} />
        </section>
      )}
    </>
  )
}

function Chat({ zone, open }: { zone: string; open: boolean }) {
  const status = useAssistantStatus()
  const ask = useAskAssistant()
  const [turns, setTurns] = useState<Turn[]>([])
  const [conversation, setConversation] = useState<number | null>(null)
  const [text, setText] = useState('')
  const input = useRef<HTMLTextAreaElement>(null)
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (open) input.current?.focus()
  }, [open, status.data])
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: 'nearest' })
  }, [turns, ask.isPending])

  if (status.isPending) return <PageLoader />
  if (!status.data?.available)
    return (
      <EmptyState title="Assistant unavailable">
        <p>You can still find a doctor and book from the menu.</p>
      </EmptyState>
    )

  const send = async (message: string) => {
    if (!message.trim() || ask.isPending) return
    setText('')
    setTurns((t) => [...t, { who: 'you', text: message, proposals: [] }])
    try {
      const reply = await ask.mutateAsync({ conversation_id: conversation, message })
      setConversation(reply.conversation_id)
      setTurns((t) => [...t, { who: 'assistant', text: reply.reply, proposals: reply.proposals }])
    } catch {
      // The server forgets a failed turn, so take it back and let them edit or resend it.
      setTurns((t) => t.slice(0, -1))
      setText(message)
    }
  }

  return (
    <>
      <div className="assistant-log" aria-live="polite">
        {turns.length === 0 && (
          <div>
            <p>Tell me who you'd like to see and when. I'll find times, and you confirm.</p>
            <div className="assistant-examples">
              {EXAMPLES.map((example) => (
                <button key={example} type="button" className="button outline small" onClick={() => void send(example)}>
                  {example}
                </button>
              ))}
            </div>
          </div>
        )}
        {turns.map((turn, i) => (
          <div key={i} className={`turn ${turn.who}`}>
            <p>{turn.text}</p>
            {turn.proposals.map((p, j) => (
              <ProposalCard key={j} proposal={p} zone={zone} />
            ))}
          </div>
        ))}
        {turns.length > 0 && !ask.isPending && (
          <button
            type="button"
            className="button outline small"
            onClick={() => {
              setTurns([])
              setConversation(null)
              ask.reset()
            }}
          >
            New chat
          </button>
        )}
        {ask.isPending && <p className="muted">Looking…</p>}
        {ask.error && (
          <p className="field-error" role="alert">
            {ask.error.message}
          </p>
        )}
        <div ref={end} />
      </div>
      <form
        className="assistant-form"
        onSubmit={(event: FormEvent) => {
          event.preventDefault()
          void send(text)
        }}
      >
        <textarea
          ref={input}
          aria-label="Your message"
          rows={2}
          maxLength={1000}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              void send(text)
            }
          }}
        />
        <button className="button primary small" disabled={!text.trim() || ask.isPending}>
          Send
        </button>
        <small>Messages are processed by Claude, made by Anthropic. Don't enter real health information.</small>
      </form>
    </>
  )
}
