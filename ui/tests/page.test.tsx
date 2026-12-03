import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, beforeEach } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'
import HauntedRoom from '../src/components/HauntedRoom'
import { STATUS_TABLE } from '../src/roomModel'
import type { Report } from '../src/roomModel'

function report(status: string, extra: Partial<Report> = {}): Report {
  return {
    targetId: `t-${status}`,
    url: `https://example.test/${status}`,
    verdict: { status, findings: [] },
    latestRunAt: '2026-01-01T00:00:00Z',
    runId: 'r-1',
    diff: null,
    counts: { new: 0, fixed: 0, unchanged: 0 },
    ...extra,
  }
}

const okState = { targetCount: 1, tabquestHomeSource: 'environment', cliFound: true, latestRunAt: null }

function serve(reports: Report[], state: object = okState): void {
  mockApi.get.mockImplementation(async (path: string) => {
    if (path.endsWith('/targets')) return { targets: reports.map((r) => ({ targetId: r.targetId, url: r.url })) }
    if (path.endsWith('/report')) return { reports }
    return state
  })
  mockApi.post.mockResolvedValue({ results: [] })
}

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
})

describe('rooms', () => {
  it('has a unique label and shape per status', () => {
    expect(new Set(STATUS_TABLE.map((s) => s.label)).size).toBe(8)
    expect(new Set(STATUS_TABLE.map((s) => s.shape)).size).toBe(8)
  })

  it.each(STATUS_TABLE.map((s) => [s.status, s.label, s.shape]))('%s renders its label and hidden shape', (status, label, shape) => {
    const { container } = render(<HauntedRoom report={report(status)} />)
    expect(screen.getByRole('button', { name: `${label}: https://example.test/${status}` })).toBeInTheDocument()
    const svg = container.querySelector('svg')
    expect(svg).toHaveAttribute('aria-hidden', 'true')
    expect(svg).toHaveAttribute('data-shape', shape)
  })

  it('expands by keyboard and closes on Escape with focus back on the button', async () => {
    const user = userEvent.setup()
    render(<HauntedRoom report={report('trap', { verdict: { status: 'trap', findings: [{ kind: 'trap', container: 'dialog', replay: ['Tab', 'Escape'], explanation: 'stuck', ordinal: 0 }] } })} />)
    const button = screen.getByRole('button')
    await user.tab()
    expect(button).toHaveFocus()
    await user.keyboard('{Enter}')
    expect(button).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByText(/Tab, Escape/)).toBeVisible()
    await user.keyboard('{Escape}')
    expect(button).toHaveAttribute('aria-expanded', 'false')
    expect(button).toHaveFocus()
  })

  it('renders hostile explanations as text only', async () => {
    const hostile = '<img src=x onerror=alert(1)><b>hi</b>'
    const user = userEvent.setup()
    const { container } = render(<HauntedRoom report={report('trap', { verdict: { status: 'trap', findings: [{ kind: 'trap', container: null, replay: [], explanation: hostile, ordinal: 0 }] } })} />)
    await user.click(screen.getByRole('button'))
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('b')).toBeNull()
    expect(container).toHaveTextContent(hostile)
  })

  it('shows the intentional-loop note beside a completed verdict', () => {
    const loop = { kind: 'intentional-loop', container: 'dialog#m', replay: ['Shift+Tab', 'Enter'], explanation: 'modal', ordinal: 0 }
    const done = { kind: 'completed', container: null, replay: ['Tab'], explanation: 'goal', ordinal: 0 }
    const { container } = render(<HauntedRoom report={report('completed', { verdict: { status: 'completed', findings: [loop, done] } })} />)
    expect(screen.getByRole('button', { name: 'Goal reached: https://example.test/completed' })).toBeInTheDocument()
    expect(screen.getByText('intentional loop (escapable modal)')).toBeInTheDocument()
    expect(container.querySelector('[data-note="intentional-loop"] svg')).toHaveAttribute('data-shape', 'warded-circle')
  })

  it('shows no intentional-loop note when no such finding exists', () => {
    render(<HauntedRoom report={report('completed')} />)
    expect(screen.queryByText('intentional loop (escapable modal)')).toBeNull()
  })

  it('shows a truncated trace as inconclusive', async () => {
    const user = userEvent.setup()
    render(<HauntedRoom report={report('inconclusive', { verdict: { status: 'inconclusive', reason: 'truncated', findings: [] } })} />)
    await user.click(screen.getByRole('button'))
    expect(screen.getByText(/result is inconclusive/)).toBeInTheDocument()
  })
})

describe('page', () => {
  it('shows loading, then the empty state', async () => {
    serve([], { ...okState, targetCount: 0 })
    render(<App />)
    expect(screen.getByText(/Loading/)).toBeInTheDocument()
    expect(await screen.findByText(/halls are empty/)).toBeInTheDocument()
  })

  it('shows an error with a working retry button', async () => {
    mockApi.get.mockRejectedValueOnce(new Error('boom'))
    render(<App />)
    expect(await screen.findByRole('alert')).toHaveTextContent('boom')
    serve([report('completed')])
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByRole('button', { name: /Goal reached/ })).toBeInTheDocument()
  })

  it('shows the setup panel and writes TABQUEST_HOME through the state route', async () => {
    serve([], { targetCount: 0, tabquestHomeSource: 'unset', cliFound: false, latestRunAt: null })
    render(<App />)
    const input = await screen.findByLabelText(/TABQUEST_HOME/)
    await userEvent.type(input, '/opt/tabquest')
    await userEvent.click(screen.getByRole('button', { name: 'Save TABQUEST_HOME' }))
    await waitFor(() => expect(mockApi.post).toHaveBeenCalledWith('/api/apps/tabquest-patrol/state', { tabquestHome: '/opt/tabquest' }))
  })

  it('runs one target and all targets, and announces a refresh', async () => {
    serve([report('completed')])
    render(<App />)
    await screen.findByRole('button', { name: /Goal reached/ })
    await userEvent.click(screen.getByRole('button', { name: /Patrol https/ }))
    expect(mockApi.post).toHaveBeenCalledWith('/api/apps/tabquest-patrol/run', { targetId: 't-completed' })
    await userEvent.click(screen.getByRole('button', { name: 'Patrol all targets' }))
    expect(mockApi.post).toHaveBeenCalledWith('/api/apps/tabquest-patrol/run', {})
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent(/refreshed|finished/))
  })

  it('renders the text table with counts and the baseline label', async () => {
    const diff = {
      hasPreviousRun: false,
      baseline: true,
      entries: [{ status: 'new' as const, key: 'k', finding: { kind: 'trap', container: 'dialog', replay: ['Tab'], explanation: 'x', ordinal: 0 } }],
    }
    serve([report('trap', { diff, counts: { new: 1, fixed: 0, unchanged: 0 } })])
    render(<App />)
    const table = await screen.findByRole('table')
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Target URL', 'Task', 'Status', 'New', 'Fixed', 'Unchanged', 'Latest run'])
    expect(within(table).getByText('No keyboard exit')).toBeInTheDocument()
    expect(screen.getAllByText(/baseline/).length).toBeGreaterThan(0)
  })
})

describe('source scan', () => {
  const root = join(__dirname, '..')
  const css = readFileSync(join(root, 'src/styles.css'), 'utf8')

  function sources(dir: string): string[] {
    return readdirSync(dir).flatMap((n) => {
      const p = join(dir, n)
      return statSync(p).isDirectory() ? sources(p) : /\.(ts|tsx)$/.test(n) ? [p] : []
    })
  }

  it('removes animation under prefers-reduced-motion', () => {
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\)[\s\S]*animation: none[\s\S]*transition: none/)
  })

  it('has a focus outline rule', () => {
    expect(css).toMatch(/:focus-visible/)
  })

  it('uses no dangerouslySetInnerHTML, no any, and no compliance conclusions', () => {
    for (const file of sources(join(root, 'src'))) {
      const text = readFileSync(file, 'utf8')
      expect(text, file).not.toMatch(/dangerouslySetInnerHTML/)
      expect(text, file).not.toMatch(/:\s*any\b|\bas any\b|<any>/)
      expect(text, file).not.toMatch(/WCAG[- ]compliant/i)
      expect(text, file).not.toMatch(/\bis accessible\b/i)
    }
  })
})
