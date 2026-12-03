import { useId, useState } from 'react'
import type { FormEvent, ReactElement } from 'react'
import type { StateInfo } from '../roomModel'

interface Props {
  state: StateInfo
  onSave: (home: string) => Promise<void>
}

export default function SetupPanel({ state, onSave }: Props): ReactElement {
  const inputId = useId()
  const [value, setValue] = useState(state.tabquestHome ?? '')
  const [busy, setBusy] = useState(false)

  const submit = (e: FormEvent): void => {
    e.preventDefault()
    if (busy || !value.trim()) return
    setBusy(true)
    void onSave(value.trim()).finally(() => setBusy(false))
  }

  return (
    <section className="setup-panel">
      <h2>Set up the TabQuest CLI</h2>
      <p>
        {state.cliProblem?.message ??
          (state.tabquestHomeSource === 'unset'
            ? 'TABQUEST_HOME is not set.'
            : 'The TabQuest CLI was not found at the configured TABQUEST_HOME.')}
      </p>
      <form onSubmit={submit}>
        <label htmlFor={inputId}>Path to a built TabQuest checkout (TABQUEST_HOME)</label>
        <input id={inputId} type="text" value={value} onChange={(e) => setValue(e.target.value)} />
        <button type="submit" aria-disabled={busy || undefined}>
          Save TABQUEST_HOME
        </button>
      </form>
    </section>
  )
}
