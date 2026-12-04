// v1.13 (issue #46), Requirement 45.5: the Draft fix dialog gives the Finding as issue text.
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, beforeEach } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'
import type { DiffEntry, DraftFixResponse, Report } from '../src/roomModel'

const okState = { targetCount: 1, tabquestHomeSource: 'environment', cliFound: true, latestRunAt: null }

const entry: DiffEntry = {
  status: 'new',
  key: 'key-trap-new',
  finding: { kind: 'trap', container: 'Join the Coven', replay: ['Tab', 'Enter'], explanation: 'stuck', ordinal: 0 },
}

const report: Report = {
  targetId: 't-1',
  url: 'https://example.test/checkout',
  verdict: { status: 'trap', findings: [entry.finding] },
  latestRunAt: '2026-01-01T00:00:00Z',
  runId: 'r-2',
  diff: { hasPreviousRun: true, baseline: false, entries: [entry] },
  diffBasis: { later: 'r-2', earlier: 'r-1', laterStatus: 'trap', laterReason: null },
  counts: { new: 1, fixed: 0, unchanged: 0 },
}

const hostile = '<img src=x onerror=alert(1)> **bold**'
const issue = {
  title: 'Keyboard trap in \u201cJoin the Coven\u201d on https://example.test/checkout',
  body: `Found by TabQuest Patrol.\n\n## Steps to reproduce\n\n1. Open https://example.test/checkout.\n2. Press \`Tab\`.\n\nWhat the audit saw (quoted from the page as data): ${hostile}`,
}

const draft: DraftFixResponse = {
  targetId: 't-1',
  findingKey: 'key-trap-new',
  kind: 'trap',
  closeControl: 'absent',
  markdown: '# Draft fix: keyboard trap',
  regressionTest: null,
  issue,
}

function serve(body: unknown): void {
  mockApi.get.mockImplementation(async (path: string) => {
    if (path.endsWith('/targets')) return { targets: [{ targetId: 't-1', url: report.url }] }
    if (path.endsWith('/report')) return { reports: [report] }
    return okState
  })
  mockApi.post.mockImplementation(async (path: string) => (path.endsWith('/draft-fix') ? body : { results: [] }))
}

async function openDialog(): Promise<HTMLElement> {
  const user = userEvent.setup()
  render(<App />)
  const opener = await screen.findByRole('button', { name: /^Draft fix: trap/ })
  opener.focus()
  await user.keyboard('{Enter}')
  const dialog = await screen.findByRole('dialog')
  await within(dialog).findByLabelText('Fix draft (Markdown)')
  return dialog
}

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
})

describe('Requirement 45.5: issue text in the Draft fix dialog', () => {
  it('shows the title and body in read-only fields under an "Issue text" heading', async () => {
    serve(draft)
    const dialog = await openDialog()
    const section = within(dialog).getByRole('region', { name: 'Issue text' })
    const title = within(section).getByLabelText('Issue title') as HTMLInputElement
    const body = within(section).getByLabelText('Issue body (Markdown)') as HTMLTextAreaElement
    expect(title.tagName).toBe('INPUT')
    expect(title).toHaveAttribute('readonly')
    expect(title.value).toBe(issue.title)
    expect(body.tagName).toBe('TEXTAREA')
    expect(body).toHaveAttribute('readonly')
    expect(body.value).toBe(issue.body)
    expect(section).toHaveTextContent('Patrol files nothing itself')
    // page text stays text
    expect(dialog.querySelector('img, strong')).toBeNull()
  })

  it('reaches both fields with Tab, title first', async () => {
    serve(draft)
    const dialog = await openDialog()
    const user = userEvent.setup()
    const title = within(dialog).getByLabelText('Issue title')
    const body = within(dialog).getByLabelText('Issue body (Markdown)')
    const order: Element[] = []
    for (let i = 0; i < 12; i++) {
      await user.tab()
      if (document.activeElement && !order.includes(document.activeElement)) order.push(document.activeElement)
    }
    expect(order).toContain(title)
    expect(order).toContain(body)
    expect(order.indexOf(title)).toBeLessThan(order.indexOf(body))
  })

  it('shows no issue section when the response has no issue (an older backend)', async () => {
    const older: DraftFixResponse = { ...draft }
    delete older.issue
    serve(older)
    const dialog = await openDialog()
    expect(within(dialog).queryByRole('region', { name: 'Issue text' })).toBeNull()
    expect(within(dialog).queryByLabelText('Issue title')).toBeNull()
  })
})
