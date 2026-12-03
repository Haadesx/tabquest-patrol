// Spec tabquest-patrol Requirement 22.4: findings a truncated run did not reach are "Not seen", never "Fixed".
import { render, screen, within } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import DiffPanel from '../src/components/DiffPanel'
import type { DiffEntry, Report } from '../src/roomModel'

const loop = { kind: 'intentional-loop', container: 'Choose your familiar', replay: ['Tab'], explanation: 'loop with an exit', ordinal: 0 }
const done = { kind: 'completed', container: null, replay: ['Enter'], explanation: 'goal', ordinal: 0 }

function report(entries: DiffEntry[]): Report {
  return {
    targetId: 't-1',
    url: 'https://example.test/',
    taskLabel: 'haunted-settings',
    verdict: { status: 'inconclusive', reason: 'truncated', findings: [] },
    latestRunAt: '2026-01-01T00:00:00Z',
    runId: 'r-2',
    diff: { hasPreviousRun: true, baseline: false, entries },
    diffBasis: { later: 'r-2', earlier: 'r-1', laterStatus: 'inconclusive', laterReason: 'truncated' },
    counts: { new: 0, fixed: 0, unchanged: 1, unseen: 1 },
  }
}

describe('unseen findings', () => {
  it('lists unseen entries under "Not seen (truncated run)" and not under Fixed', () => {
    render(<DiffPanel report={report([
      { status: 'unchanged', key: 'c', finding: done },
      { status: 'unseen', key: 'l', finding: loop },
    ])} />)
    const heading = screen.getByRole('heading', { name: 'Not seen (truncated run) (1)' })
    const group = heading.parentElement as HTMLElement
    expect(within(group).getByText(/not fixed/)).toBeInTheDocument()
    expect(within(group).getByText(/Choose your familiar/)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Fixed (0)' })).toBeInTheDocument()
  })

  it('hides the group when nothing is unseen', () => {
    render(<DiffPanel report={report([{ status: 'unchanged', key: 'c', finding: done }])} />)
    expect(screen.queryByRole('heading', { name: /Not seen/ })).toBeNull()
  })
})
