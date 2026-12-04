// Spec tabquest-patrol Requirement 20.5-20.6: Targets on one URL are told apart by their task label.
import { render, screen, waitFor, within } from '@testing-library/react'
import { describe, it, expect, beforeEach } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'
import { runButtonText, targetName } from '../src/roomModel'
import type { Report } from '../src/roomModel'

const URL = 'https://haadesx.github.io/Kiroween26/fixtures/'

function report(targetId: string, status: string, taskLabel?: string): Report {
  return {
    targetId,
    url: URL,
    ...(taskLabel !== undefined ? { taskLabel } : {}),
    verdict: { status, findings: [] },
    latestRunAt: '2026-01-01T00:00:00Z',
    runId: 'r-1',
    diff: { hasPreviousRun: false, baseline: true, entries: [] },
    counts: { new: 0, fixed: 0, unchanged: 0 },
  }
}

function serve(reports: Report[]): void {
  mockApi.get.mockImplementation(async (path: string) => {
    if (path.endsWith('/targets')) return { targets: reports.map((r) => ({ targetId: r.targetId, url: r.url, taskLabel: r.taskLabel })) }
    if (path.endsWith('/report')) return { reports }
    return { targetCount: reports.length, tabquestHomeSource: 'state', cliFound: true, latestRunAt: null }
  })
  mockApi.post.mockResolvedValue({ results: [] })
}

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
})

describe('task labels', () => {
  it('gives same-URL Targets distinct room, run-button and region names', async () => {
    serve([
      report('t-1', 'completed', 'cursed-checkout-fixed'),
      report('t-2', 'completed', 'haunted-settings'),
      report('t-3', 'trap', 'cursed-checkout'),
    ])
    render(<App />)
    await waitFor(() => expect(screen.getByText('Text version of the rooms')).toBeInTheDocument())

    const rooms = screen.getAllByRole('button', { name: /^(Goal reached|No keyboard exit): / })
    expect(rooms.map((b) => b.getAttribute('aria-label'))).toEqual([
      `Goal reached: ${URL} (cursed-checkout-fixed)`,
      `Goal reached: ${URL} (haunted-settings)`,
      `No keyboard exit: ${URL} (cursed-checkout)`,
    ])
    const runs = screen.getAllByRole('button', { name: /^Patrol .+ on / })
    expect(runs.map((b) => b.getAttribute('aria-label'))).toEqual([
      `Patrol cursed-checkout-fixed on ${URL}`,
      `Patrol haunted-settings on ${URL}`,
      `Patrol cursed-checkout on ${URL}`,
    ])
    // Requirement 47.1: the button paints the task label; the URL is in its name only.
    expect(runs.map((b) => b.textContent)).toEqual([
      'Patrol cursed-checkout-fixed',
      'Patrol haunted-settings',
      'Patrol cursed-checkout',
    ])
    expect(new Set(rooms.map((b) => b.getAttribute('aria-label'))).size).toBe(3)
    expect(screen.getByRole('region', { name: `Changes for ${URL} (haunted-settings)` })).toBeInTheDocument()
  })

  it('shows the task in its own table column', async () => {
    serve([report('t-1', 'completed', 'haunted-settings')])
    render(<App />)
    const table = await screen.findByRole('table')
    expect(within(table).getByRole('columnheader', { name: 'Task' })).toBeInTheDocument()
    expect(within(table).getByRole('cell', { name: 'haunted-settings' })).toBeInTheDocument()
  })

  it('falls back to the URL alone when the backend sends no taskLabel', async () => {
    serve([report('t-1', 'completed')])
    render(<App />)
    expect(await screen.findByRole('button', { name: `Goal reached: ${URL}` })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: `Patrol ${URL}` })).toBeInTheDocument()
    expect(targetName({ url: URL })).toBe(URL)
    expect(runButtonText({ url: URL, taskLabel: '' })).toBe(`Patrol ${URL}`)
  })
})
