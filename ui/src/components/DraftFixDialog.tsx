import { useEffect, useId, useRef, useState } from 'react'
import type { KeyboardEvent, ReactElement } from 'react'
import { useAppApi } from '@kirocrew/app-sdk'
import { findingText, readableError, targetName } from '../roomModel'
import type { DiffEntry, DraftFixResponse, Report } from '../roomModel'

const BASE = '/api/apps/tabquest-patrol'

interface Props {
  report: Report
  entry: DiffEntry
  /** Called once the dialog has closed. The caller returns focus to the opener. */
  onClose: () => void
}

// The dialog practises the fix it drafts: a native modal <dialog> opened with
// showModal(), focus moved inside on open, Escape closes it, a real
// <button aria-label="Close">, and focus goes back to the opener on close.
export default function DraftFixDialog({ report, entry, onClose }: Props): ReactElement {
  const api = useAppApi()
  const dialogRef = useRef<HTMLDialogElement>(null)
  const closeRef = useRef<HTMLButtonElement>(null)
  const onCloseRef = useRef(onClose)
  const titleId = useId()
  const specId = useId()
  const issueId = useId()
  const [draft, setDraft] = useState<DraftFixResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    onCloseRef.current = onClose
  }, [onClose])

  useEffect(() => {
    const d = dialogRef.current
    if (!d) return
    const handleClose = (): void => onCloseRef.current()
    const handleCancel = (e: Event): void => {
      e.preventDefault()
      d.close()
    }
    d.addEventListener('close', handleClose)
    d.addEventListener('cancel', handleCancel)
    if (!d.open) d.showModal()
    closeRef.current?.focus()
    return () => {
      d.removeEventListener('close', handleClose)
      d.removeEventListener('cancel', handleCancel)
      if (d.open) d.close()
    }
  }, [])

  useEffect(() => {
    let live = true
    api
      .post(`${BASE}/draft-fix`, { targetId: report.targetId, findingKey: entry.key })
      .then((r) => {
        if (live) setDraft(r as DraftFixResponse)
      })
      .catch((e: unknown) => {
        if (live) setError(readableError(e, 'The fix draft could not be made.'))
      })
    return () => {
      live = false
    }
  }, [api, report.targetId, entry.key])

  const close = (): void => {
    dialogRef.current?.close()
  }

  const onKeyDown = (e: KeyboardEvent<HTMLDialogElement>): void => {
    if (e.key === 'Escape') {
      e.preventDefault()
      e.stopPropagation()
      close()
    }
  }

  return (
    <dialog ref={dialogRef} className="draft-fix" aria-labelledby={titleId} onKeyDown={onKeyDown}>
      <div className="draft-fix-head">
        <h2 id={titleId}>
          Draft fix: {findingText(entry.finding)}
        </h2>
        <button ref={closeRef} type="button" className="dialog-close" aria-label="Close" onClick={close}>
          <span aria-hidden="true">×</span>
        </button>
      </div>
      <p className="draft-fix-url">{targetName(report)}</p>
      {draft === null && error === null && <p role="status">Drafting the fix from the trace.</p>}
      {error !== null && (
        <div className="error" role="alert">
          <p>{error}</p>
        </div>
      )}
      {draft !== null && (
        <>
          <p>
            Regression test:{' '}
            {draft.regressionTest ? (
              <>
                <code>{draft.regressionTest.path}</code> (in the app storage directory)
              </>
            ) : (
              <>not generated: {draft.regressionTestProblem?.message ?? 'codegen did not run'}</>
            )}
          </p>
          <pre className="draft-fix-text" tabIndex={0} aria-label="Fix draft (Markdown)">
            {draft.markdown}
          </pre>
          {draft.regressionTest?.source !== undefined && (
            <div className="draft-fix-spec">
              <label htmlFor={specId}>
                Regression test: save as tests/generated/{draft.regressionTest.fileName} in your TabQuest checkout
              </label>
              <textarea id={specId} readOnly rows={12} spellCheck={false} value={draft.regressionTest.source} />
            </div>
          )}
          {draft.regressionTest?.sourceProblem !== undefined && (
            <p>Regression test text not shown: {draft.regressionTest.sourceProblem}</p>
          )}
          {draft.issue !== undefined && (
            <section className="draft-fix-issue" aria-labelledby={`${issueId}-h`}>
              <h3 id={`${issueId}-h`}>Issue text</h3>
              <p>Copy these into your issue tracker. Patrol files nothing itself.</p>
              <label htmlFor={`${issueId}-title`}>Issue title</label>
              <input id={`${issueId}-title`} type="text" readOnly spellCheck={false} value={draft.issue.title} />
              <label htmlFor={`${issueId}-body`}>Issue body (Markdown)</label>
              <textarea id={`${issueId}-body`} readOnly rows={10} spellCheck={false} value={draft.issue.body} />
            </section>
          )}
        </>
      )}
      <p className="draft-fix-note">A draft from a bounded keyboard audit. It is not a compliance check.</p>
    </dialog>
  )
}
