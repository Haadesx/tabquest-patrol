import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, beforeEach } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'
import { historyLine, historySummary } from '../src/roomModel'
import type { HistoryEntry, Report } from '../src/roomModel'

// v1.12 (issue #42): run history under each room (Requirement 44.4).

const okState = { targetCount: 1, tabquestHomeSource: 'environment', cliFound: true, latestRunAt: null }

function entry(over: Partial<HistoryEntry>): HistoryEntry {
  return { runId: 'r', startedAt: '2026-12-04T01:31:13Z', status: 'trap', exitCode: 1, findingCount: 2, change: null, ...over }
}

const history: HistoryEntry[] = [
  entry({ runId: 'r-3', startedAt: '2026-12-04T01:31:13Z', change: { baseline: false, new: 1, fixed: 0, unchanged: 2, unseen: 0 } }),
  entry({ runId: 'r-2', startedAt: '2026-12-04T01:20:00Z', status: 'error', exitCode: 2, findingCount: 0, change: null }),
  entry({ runId: 'r-1', startedAt: '2026-12-04T01:10:00Z', status: 'completed', exitCode: 0, change: { baseline: false, new: 2, fixed: 2, unchanged: 0, unseen: 0 } }),
  entry({ runId: 'r-0', startedAt: '2026-12-04T01:00:00Z', change: { baseline: true, new: 2, fixed: 0, unchanged: 0, unseen: 0 } }),
]

function report(h: HistoryEntry[]): Report {
  return {
    targetId: 't-1',
    url: 'https://example.test/checkout',
    taskLabel: 'cursed-checkout',
    verdict: { status: 'trap', findings: [] },
    latestRunAt: '2026-12-04T01:31:13Z',
    runId: 'r-3',
    diff: { hasPreviousRun: true, baseline: false, entries: [] },
    counts: { new: 1, fixed: 0, unchanged: 2 },
    history: h,
  }
}

function serve(reports: Report[]): void {
  mockApi.get.mockImplementation(async (path: string) => {
    if (path.endsWith('/targets')) return { targets: reports.map((r) => ({ targetId: r.targetId, url: r.url })) }
    if (path.endsWith('/report')) return { reports }
    return okState
  })
}

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
})

describe('historyLine and historySummary', () => {
  it('writes one line per entry as the spec says', () => {
    expect(history.map(historyLine)).toEqual([
      '2026-12-04 01:31:13 UTC: No keyboard exit (1 new)',
      '2026-12-04 01:20:00 UTC: Patrol error (exit 2)',
      '2026-12-04 01:10:00 UTC: Goal reached (2 new, 2 fixed)',
      '2026-12-04 01:00:00 UTC: No keyboard exit (baseline)',
    ])
    expect(historyLine(entry({ change: { baseline: false, new: 0, fixed: 0, unchanged: 3, unseen: 0 } }))).toBe(
      '2026-12-04 01:31:13 UTC: No keyboard exit (no change)',
    )
    expect(historyLine(entry({ status: 'inconclusive', change: { baseline: false, new: 0, fixed: 0, unchanged: 0, unseen: 2 } }))).toBe(
      '2026-12-04 01:31:13 UTC: Inconclusive (2 not seen)',
    )
    expect(historyLine(entry({ status: 'not-run', exitCode: null, change: null }))).toBe('2026-12-04 01:31:13 UTC: Not yet patrolled')
    expect(historySummary(4)).toBe('Run history (4 runs)')
    expect(historySummary(1)).toBe('Run history (1 run)')
  })
})

describe('Requirement 44.4: the run history disclosure', () => {
  it('is a native disclosure under the room that opens and lists every run', async () => {
    serve([report(history)])
    const user = userEvent.setup()
    render(<App />)
    const summary = await screen.findByText('Run history (4 runs)')
    expect(summary.tagName).toBe('SUMMARY')
    const details = summary.closest('details') as HTMLDetailsElement
    expect(details.open).toBe(false)
    // jsdom neither puts <summary> in the Tab order nor runs Enter-on-summary, as browsers do,
    // so the toggle is a click here; Tab and Enter are checked in real Chromium in Crew.
    await user.click(summary)
    expect(details.open).toBe(true)
    const items = within(details).getAllByRole('listitem').map((li) => li.textContent)
    expect(items).toEqual(history.map(historyLine))
  })

  it('is absent for a Target that never ran', async () => {
    serve([{ ...report([]), verdict: { status: 'not-run', findings: [] }, runId: null, latestRunAt: null, diff: null }])
    render(<App />)
    await screen.findByText('Patrol all targets')
    expect(screen.queryByText(/^Run history/)).toBeNull()
  })
})
