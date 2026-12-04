import { useEffect, useId, useRef, useState } from 'react'
import type { KeyboardEvent, ReactElement } from 'react'
import { removeButtonText, targetName } from '../roomModel'
import type { Report } from '../roomModel'

interface Props {
  report: Report
  disabled: boolean
  /** Sends the DELETE. Resolves true when the Target is gone, false when it was refused. */
  onRemove: (report: Report) => Promise<boolean>
}

// v1.5 (issue #16, Requirement 32): an inline confirmation, not a modal, so it traps nothing.
export default function RemoveTarget({ report, disabled, onRemove }: Props): ReactElement {
  const id = useId()
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const openerRef = useRef<HTMLButtonElement>(null)
  const keepRef = useRef<HTMLButtonElement>(null)
  const returnFocus = useRef(false)

  useEffect(() => {
    if (confirming) keepRef.current?.focus()
    else if (returnFocus.current) {
      returnFocus.current = false
      openerRef.current?.focus()
    }
  }, [confirming])

  const close = (): void => {
    returnFocus.current = true
    setConfirming(false)
  }

  // Requirement 34: while the removal runs, the buttons keep focus but do nothing.
  const keep = (): void => {
    if (!busy) close()
  }

  const onKeyDown = (e: KeyboardEvent): void => {
    if (e.key === 'Escape') {
      e.preventDefault()
      keep()
    }
  }

  const remove = (): void => {
    if (busy || disabled) return
    setBusy(true)
    void onRemove(report).then((removed) => {
      if (removed) return
      setBusy(false)
      close()
    })
  }
  return (
    <>
      <button
        type="button"
        ref={openerRef}
        onClick={() => {
          if (!disabled && !busy) setConfirming(true)
        }}
        aria-disabled={disabled || busy || undefined}
        aria-label={removeButtonText(report)}
      >
        Remove
      </button>
      {confirming && (
        <div className="confirm-remove" role="group" aria-labelledby={`${id}-q`} onKeyDown={onKeyDown}>
          <p id={`${id}-q`}>Remove {targetName(report)} and its runs?</p>
          <button type="button" className="danger" onClick={remove} aria-disabled={busy || disabled || undefined}>
            Remove
          </button>
          <button type="button" ref={keepRef} onClick={keep} aria-disabled={busy || undefined}>
            Keep
          </button>
        </div>
      )}
    </>
  )
}
