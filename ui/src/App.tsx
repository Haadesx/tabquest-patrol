import { useCallback, useEffect, useRef, useState } from 'react'
import type { ReactElement } from 'react'
import { useAppApi } from '@kirocrew/app-sdk'
import HauntedRoom from './components/HauntedRoom'
import TextTable from './components/TextTable'
import DiffPanel from './components/DiffPanel'
import RunHistory from './components/RunHistory'
import EmptyState from './components/EmptyState'
import LiveRegion from './components/LiveRegion'
import SetupPanel from './components/SetupPanel'
import DraftFixDialog from './components/DraftFixDialog'
import AddTargetForm from './components/AddTargetForm'
import RemoveTarget from './components/RemoveTarget'
import { STATUS_TABLE, readableError, runButtonLabel, runButtonText, targetName } from './roomModel'
import type { DiffEntry, Report, ReportsResponse, StateInfo, TargetRequest, TargetsResponse } from './roomModel'
import css from './styles.css?inline'

const BASE = '/api/apps/tabquest-patrol'

function needsSetup(st: StateInfo): boolean {
  return st.tabquestHomeSource === 'unset' || !st.cliFound
}

export default function App(): ReactElement {
  const api = useAppApi()
  const [reports, setReports] = useState<Report[] | null>(null)
  const [state, setState] = useState<StateInfo | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [running, setRunning] = useState(false)
  const [announce, setAnnounce] = useState('')
  const [draft, setDraft] = useState<{ report: Report; entry: DiffEntry } | null>(null)
  const [removing, setRemoving] = useState(false)
  const openerRef = useRef<HTMLButtonElement | null>(null)
  const headingRef = useRef<HTMLHeadingElement>(null)

  // Returns the refreshed state, or null when the refresh failed (Requirement 37 needs it).
  const refresh = useCallback(async (): Promise<StateInfo | null> => {
    try {
      const [targets, rep, st] = await Promise.all([
        api.get(`${BASE}/targets`) as Promise<TargetsResponse>,
        api.get(`${BASE}/report`) as Promise<ReportsResponse>,
        api.get(`${BASE}/state`) as Promise<StateInfo>,
      ])
      setReports(rep.reports)
      setState(st)
      setError(null)
      setAnnounce(`Patrol log refreshed: ${targets.targets.length} targets.`)
      return st
    } catch (e) {
      setError(readableError(e, 'The patrol log could not be loaded.'))
      return null
    }
  }, [api])

  useEffect(() => {
    void refresh()
  }, [refresh])

  // Requirement 34: busy buttons keep focus (aria-disabled) and ignore activation here.
  const busy = running || removing

  const run = async (targetId?: string): Promise<void> => {
    if (busy) return
    setRunning(true)
    setAnnounce('Patrol started.')
    try {
      await api.post(`${BASE}/run`, targetId ? { targetId } : {})
      await refresh()
      setAnnounce('Patrol finished and the log was refreshed.')
    } catch (e) {
      const names = Object.fromEntries((reports ?? []).map((r) => [r.targetId, targetName(r)]))
      setError(readableError(e, 'The patrol failed.', names))
    } finally {
      setRunning(false)
    }
  }

  const saveHome = async (home: string): Promise<void> => {
    try {
      await api.post(`${BASE}/state`, { tabquestHome: home })
    } catch (e) {
      setError(readableError(e, 'TABQUEST_HOME could not be saved.'))
      return
    }
    // Requirement 37: the panel unmounts when setup is no longer needed, taking the focused
    // control with it, so focus moves to the heading first. Otherwise the panel and focus stay.
    const st = await refresh()
    if (st === null) return
    if (!needsSetup(st)) {
      headingRef.current?.focus()
      setAnnounce('TABQUEST_HOME saved. The TabQuest CLI was found.')
    } else {
      const problem = st.cliProblem?.message
      setAnnounce(`TABQUEST_HOME saved, but the TabQuest CLI was not found.${problem ? ` ${problem}` : ''}`)
    }
  }

  // v1.5 (issue #16): add and remove Targets on the page (Requirements 31 and 32).
  const addTarget = async (body: Extract<TargetRequest, { ok: true }>['body']): Promise<void> => {
    await api.post(`${BASE}/targets`, body)
    await refresh()
    setAnnounce(`Target added: ${body.url}.`)
  }

  const removeTarget = async (report: Report): Promise<boolean> => {
    setRemoving(true)
    try {
      await api.del(`${BASE}/targets?targetId=${encodeURIComponent(report.targetId)}`)
    } catch (e) {
      const names = Object.fromEntries((reports ?? []).map((r) => [r.targetId, targetName(r)]))
      setError(readableError(e, 'The Target could not be removed.', names))
      setRemoving(false)
      return false
    }
    setRemoving(false)
    await refresh()
    setAnnounce(`Removed ${targetName(report)}.`)
    headingRef.current?.focus()
    return true
  }

  const openDraft = (report: Report, entry: DiffEntry, opener: HTMLButtonElement): void => {
    openerRef.current = opener
    setDraft({ report, entry })
  }

  const closeDraft = useCallback((): void => {
    setDraft(null)
    openerRef.current?.focus()
  }, [])

  const showSetup = state !== null && needsSetup(state)

  return (
    <main className="patrol">
      <style>{css}</style>
      <header>
        <h1 ref={headingRef} tabIndex={-1}>
          Patrol log
        </h1>
        <p>A bounded keyboard audit (Tab, Shift+Tab, Enter, Space, Escape). It is not a compliance check.</p>
      </header>
      <LiveRegion message={announce} />

      {error !== null && (
        <div className="error" role="alert">
          <p>{error}</p>
          <button type="button" onClick={() => void refresh()}>
            Retry
          </button>
        </div>
      )}

      {reports === null && error === null && <p>Loading the patrol log…</p>}

      {showSetup && state !== null && <SetupPanel state={state} onSave={saveHome} />}

      {reports !== null && reports.length === 0 && <EmptyState />}

      {reports !== null && reports.length > 0 && (
        <>
          <div className="actions">
            <button type="button" onClick={() => void run()} aria-disabled={busy || undefined}>
              Patrol all targets
            </button>
          </div>
          <div className="rooms">
            {reports.map((r) => (
              <div key={r.targetId} className="room-wrap">
                <HauntedRoom report={r} />
                <div className="room-actions">
                  <button
                    type="button"
                    className="run-button"
                    onClick={() => void run(r.targetId)}
                    aria-disabled={busy || undefined}
                    aria-label={runButtonText(r)}
                  >
                    {runButtonLabel(r)}
                  </button>
                  <RemoveTarget report={r} disabled={busy} onRemove={removeTarget} />
                </div>
                <RunHistory report={r} />
              </div>
            ))}
          </div>
          <TextTable reports={reports} />
          {reports.map((r) => (
            <DiffPanel key={r.targetId} report={r} onDraftFix={openDraft} />
          ))}
        </>
      )}

      {reports !== null && <AddTargetForm onAdd={addTarget} disabled={busy} />}

      {draft !== null && <DraftFixDialog report={draft.report} entry={draft.entry} onClose={closeDraft} />}

      <section className="legend">
        <h2>Legend</h2>
        <ul>
          {STATUS_TABLE.map((s) => (
            <li key={s.status}>
              <strong>{s.label}</strong>: {s.description}
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
