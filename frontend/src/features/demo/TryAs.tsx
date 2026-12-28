import { PEOPLE, type Persona } from './people'

export function TryAs({ busy, onPick }: { busy: boolean; onPick: (persona: Persona) => void }) {
  return (
    <section className="try-as" aria-labelledby="try-as-title">
      <h2 id="try-as-title">Try the demo</h2>
      <p className="muted">
        No account needed. You get a private copy for 24 hours, and you can switch person at any time.
      </p>
      <div className="try-grid">
        {PEOPLE.map((p) => (
          <button key={p.key} type="button" className="try-button" disabled={busy} onClick={() => onPick(p.key)}>
            <strong>{p.name}</strong>
            <small>{p.about}</small>
          </button>
        ))}
      </div>
    </section>
  )
}
