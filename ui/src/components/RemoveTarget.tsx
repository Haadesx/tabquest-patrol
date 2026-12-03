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

  const keep = (): void => {
    returnFocus.current = true
    setConfirming(false)
  }

  const onKeyDown = (e: KeyboardEvent): void => {
    if (e.key === 'Escape') {
      e.preventDefault()
      keep()
    }
  }

  const remove = (): void => {
    setBusy(true)
    void onRemove(report).then((removed) => {
      if (removed) return
      setBusy(false)
      keep()
    })
  }

  return (
    <>
      <button type="button" ref={openerRef} onClick={() => setConfirming(true)} disabled={disabled || busy || confirming}>
        {removeButtonText(report)}
      </button>
      {confirming && (
        <div className="confirm-remove" role="group" aria-labelledby={`${id}-q`} onKeyDown={onKeyDown}>
          <p id={`${id}-q`}>Remove {targetName(report)} and its runs?</p>
          <button type="button" className="danger" onClick={remove} disabled={busy}>
            Remove
          </button>
          <button type="button" ref={keepRef} onClick={keep} disabled={busy}>
            Keep
          </button>
        </div>
      )}
    </>
  )
}
