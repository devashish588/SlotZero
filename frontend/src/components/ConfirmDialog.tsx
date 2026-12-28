import { useEffect, useId, useRef, type ReactNode } from 'react'

interface Props {
  title: string
  confirmLabel: string
  busyLabel?: string
  cancelLabel?: string
  danger?: boolean
  busy?: boolean
  error?: string | null
  onConfirm: () => void
  onClose: () => void
  children: ReactNode
}

/** Native modal dialog: the browser traps focus, restores it on close, and handles Escape. */
export function ConfirmDialog({
  title,
  confirmLabel,
  busyLabel = 'Working…',
  cancelLabel = 'Go back',
  danger = false,
  busy = false,
  error,
  onConfirm,
  onClose,
  children,
}: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
    return () => dialog?.close()
  }, [])

  return (
    <dialog
      ref={ref}
      className="dialog"
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        if (!busy) onClose()
      }}
    >
      <h2 id={titleId}>{title}</h2>
      {children}
      {error && (
        <div className="notice error" role="alert">
          <span aria-hidden="true">!</span>
          <div className="notice-body">{error}</div>
        </div>
      )}
      <div className="dialog-actions">
        <button type="button" className="button outline" disabled={busy} onClick={onClose}>
          {cancelLabel}
        </button>
        <button
          type="button"
          className={`button ${danger ? 'danger' : 'primary'}`}
          disabled={busy}
          onClick={onConfirm}
        >
          {busy ? busyLabel : confirmLabel}
        </button>
      </div>
    </dialog>
  )
}
