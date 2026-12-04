import { useId, useRef, useState } from 'react'
import type { FormEvent, ReactElement } from 'react'
import { errorField, readableError, targetRequest } from '../roomModel'
import type { TaskMode, TargetRequest } from '../roomModel'

type Body = Extract<TargetRequest, { ok: true }>['body']

interface Props {
  /** Sends `POST targets`. Rejects with the SDK's error when the route refuses. */
  onAdd: (body: Body) => Promise<void>
  /** A patrol or a removal is running (Requirement 31.6). */
  disabled: boolean
}

// v1.5 (issue #16, Requirement 31): add a Target without a developer console.
export default function AddTargetForm({ onAdd, disabled }: Props): ReactElement {
  const id = useId()
  const [url, setUrl] = useState('')
  const [mode, setMode] = useState<TaskMode>('goal')
  const [value, setValue] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState<{ field: 'url' | 'value'; message: string } | null>(null)
  const urlRef = useRef<HTMLInputElement>(null)
  const valueRef = useRef<HTMLInputElement>(null)

  const focusField = (field: 'url' | 'value'): void => {
    ;(field === 'url' ? urlRef : valueRef).current?.focus()
  }

  const submit = (e: FormEvent): void => {
    e.preventDefault()
    if (busy || disabled) return
    const req = targetRequest(url, mode, value)
    if (!req.ok) {
      setProblem({ field: req.field, message: req.message })
      focusField(req.field)
      return
    }
    setProblem(null)
    setBusy(true)
    onAdd(req.body)
      .then(() => {
        setUrl('')
        setValue('')
      })
      .catch((err: unknown) => {
        const field = errorField(err)
        setProblem({ field, message: readableError(err, 'The Target could not be added.') })
        focusField(field)
      })
      .finally(() => setBusy(false))
  }

  const errorId = `${id}-error`
  const hintId = `${id}-goal-hint`
  // Requirement 42: a goal-text task starts at the Target URL, so the URL must be the page of the flow.
  const valueDescribedBy =
    [problem?.field === 'value' ? errorId : '', mode === 'goal' ? hintId : ''].filter(Boolean).join(' ') || undefined
  const valueLabel = mode === 'goal' ? 'Goal text the page must show' : 'Path to a .task.json file on the gateway machine'

  return (
    <section className="add-target" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>Add a Target</h2>
      <form onSubmit={submit} noValidate>
        <div className="field">
          <label htmlFor={`${id}-url`}>Page URL (http or https)</label>
          <input
            ref={urlRef}
            id={`${id}-url`}
            type="text"
            inputMode="url"
            autoComplete="url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            aria-invalid={problem?.field === 'url' ? true : undefined}
            aria-describedby={problem?.field === 'url' ? errorId : undefined}
          />
        </div>
        <fieldset>
          <legend>Task</legend>
          <label>
            <input type="radio" name={`${id}-mode`} value="goal" checked={mode === 'goal'} onChange={() => setMode('goal')} />
            Goal text (Patrol writes the task)
          </label>
          <label>
            <input type="radio" name={`${id}-mode`} value="path" checked={mode === 'path'} onChange={() => setMode('path')} />
            Task file path
          </label>
        </fieldset>
        <div className="field">
          <label htmlFor={`${id}-value`}>{valueLabel}</label>
          <input
            ref={valueRef}
            id={`${id}-value`}
            type="text"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            aria-invalid={problem?.field === 'value' ? true : undefined}
            aria-describedby={valueDescribedBy}
          />
          {mode === 'goal' && (
            <p id={hintId} className="field-hint">
              Give the URL of the page where this flow happens, not a site index. From an index, Patrol also explores
              every linked page and often stops at its limits with an inconclusive result.
            </p>
          )}
        </div>
        {problem !== null && (
          <p id={errorId} className="field-error" role="alert">
            {problem.message}
          </p>
        )}
        <button type="submit" aria-disabled={busy || disabled || undefined}>
          Add Target
        </button>
      </form>
    </section>
  )
}
