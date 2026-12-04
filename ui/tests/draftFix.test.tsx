import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'
import { canDraftFix } from '../src/roomModel'
import type { DiffEntry, DraftFixResponse, Finding, Report } from '../src/roomModel'

const okState = { targetCount: 1, tabquestHomeSource: 'environment', cliFound: true, latestRunAt: null }

function finding(kind: string, container: string | null = 'Join the Coven'): Finding {
  return { kind, container, replay: ['Shift+Tab', 'Enter'], explanation: `${kind} explanation`, ordinal: 0 }
}

function entry(kind: string, status: DiffEntry['status'] = 'new', container: string | null = 'Join the Coven'): DiffEntry {
  return { status, key: `key-${kind}-${status}`, finding: finding(kind, container) }
}

function report(entries: DiffEntry[], laterStatus = 'trap'): Report {
  return {
    targetId: 't-1',
    url: 'https://example.test/checkout',
    verdict: { status: laterStatus, findings: entries.map((e) => e.finding) },
    latestRunAt: '2026-01-01T00:00:00Z',
    runId: 'r-2',
    diff: { hasPreviousRun: true, baseline: false, entries },
    diffBasis: { later: 'r-2', earlier: 'r-1', laterStatus, laterReason: laterStatus === 'inconclusive' ? 'truncated' : null },
    counts: { new: entries.length, fixed: 0, unchanged: 0 },
  }
}

const hostile = '<img src=x onerror=alert(1)> **bold** [link](javascript:alert(1))'

const draftBody: DraftFixResponse = {
  targetId: 't-1',
  findingKey: 'key-trap-new',
  kind: 'trap',
  closeControl: 'absent',
  markdown: `# Draft fix: keyboard trap\n\n- What the CLI saw: ${hostile}\n\n1. Escape closes the container.`,
  regressionTest: { path: 'codegen/t-1/cursed-checkout.spec.ts', fileName: 'cursed-checkout.spec.ts' },
}

function serve(reports: Report[], draft: () => Promise<unknown> = async () => draftBody): void {
  mockApi.get.mockImplementation(async (path: string) => {
    if (path.endsWith('/targets')) return { targets: reports.map((r) => ({ targetId: r.targetId, url: r.url })) }
    if (path.endsWith('/report')) return { reports }
    return okState
  })
  mockApi.post.mockImplementation(async (path: string) => {
    if (path.endsWith('/draft-fix')) return draft()
    return { results: [] }
  })
}

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
})

describe('canDraftFix', () => {
  it('allows trap and blocked entries that are still present in a non-inconclusive run', () => {
    const r = report([])
    expect(canDraftFix(r, entry('trap'))).toBe(true)
    expect(canDraftFix(r, entry('blocked', 'unchanged'))).toBe(true)
    expect(canDraftFix(r, entry('trap', 'fixed'))).toBe(false)
    for (const kind of ['intentional-loop', 'completed', 'focus-lost']) expect(canDraftFix(r, entry(kind))).toBe(false)
    expect(canDraftFix(report([], 'inconclusive'), entry('trap'))).toBe(false)
  })
})

describe('Draft fix buttons', () => {
  it('shows one native button per trap or blocked finding and none for other kinds', async () => {
    serve([report([entry('trap'), entry('blocked', 'unchanged', null), entry('intentional-loop'), entry('focus-lost'), entry('trap', 'fixed', 'Old')])])
    render(<App />)
    const buttons = await screen.findAllByRole('button', { name: /^Draft fix/ })
    expect(buttons.map((b) => b.getAttribute('aria-label'))).toEqual([
      'Draft fix: trap in Join the Coven (https://example.test/checkout)',
      'Draft fix: blocked, no container (https://example.test/checkout)',
    ])
    for (const b of buttons) {
      expect(b.tagName).toBe('BUTTON')
      expect(b).toHaveTextContent('Draft fix')
    }
  })

  it('shows no Draft fix button when the diffed run is inconclusive', async () => {
    serve([report([entry('trap')], 'inconclusive')])
    render(<App />)
    await screen.findByRole('table')
    expect(screen.queryByRole('button', { name: /^Draft fix/ })).toBeNull()
  })
})

describe('Draft fix dialog', () => {
  it('opens a modal dialog by keyboard, moves focus in, and shows the draft as plain text', async () => {
    const showModal = vi.spyOn(HTMLDialogElement.prototype, 'showModal')
    serve([report([entry('trap')])])
    const user = userEvent.setup()
    const { container } = render(<App />)
    const opener = await screen.findByRole('button', { name: 'Draft fix: trap in Join the Coven (https://example.test/checkout)' })
    opener.focus()
    await user.keyboard('{Enter}')

    const dialog = await screen.findByRole('dialog', { name: 'Draft fix: trap in Join the Coven' })
    expect(dialog.tagName).toBe('DIALOG')
    expect(dialog).toHaveAttribute('open')
    expect(showModal).toHaveBeenCalledTimes(1)
    const close = within(dialog).getByRole('button', { name: 'Close' })
    expect(close).toHaveFocus()
    expect(dialog.contains(document.activeElement)).toBe(true)

    expect(mockApi.post).toHaveBeenCalledWith('/api/apps/tabquest-patrol/draft-fix', { targetId: 't-1', findingKey: 'key-trap-new' })
    const text = await within(dialog).findByLabelText('Fix draft (Markdown)')
    expect(text.tagName).toBe('PRE')
    expect(text.textContent).toBe(draftBody.markdown)
    expect(text.children).toHaveLength(0)
    expect(container.querySelector('dialog img, dialog strong, dialog a, dialog h1')).toBeNull()
    expect(within(dialog).getByText('codegen/t-1/cursed-checkout.spec.ts')).toBeInTheDocument()
  })

  it('closes on Escape and returns focus to the Draft fix button', async () => {
    serve([report([entry('trap'), entry('blocked', 'new', null)])])
    const user = userEvent.setup()
    render(<App />)
    const opener = await screen.findByRole('button', { name: 'Draft fix: blocked, no container (https://example.test/checkout)' })
    await user.click(opener)
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByLabelText('Fix draft (Markdown)')
    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(opener).toHaveFocus()
  })

  it('closes with the Close button and returns focus to the opener', async () => {
    serve([report([entry('trap')])])
    const user = userEvent.setup()
    render(<App />)
    const opener = await screen.findByRole('button', { name: 'Draft fix: trap in Join the Coven (https://example.test/checkout)' })
    await user.click(opener)
    const dialog = await screen.findByRole('dialog')
    const close = within(dialog).getByRole('button', { name: 'Close' })
    close.focus()
    await user.keyboard(' ')
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(opener).toHaveFocus()
  })

  it('shows a route failure in an alert and keeps the close button', async () => {
    serve([report([entry('trap')])], async () => {
      throw new Error('the latest usable run is inconclusive')
    })
    const user = userEvent.setup()
    render(<App />)
    const opener = await screen.findByRole('button', { name: /^Draft fix/ })
    await user.click(opener)
    const dialog = await screen.findByRole('dialog')
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('the latest usable run is inconclusive')
    const close = within(dialog).getByRole('button', { name: 'Close' })
    await user.click(close)
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(opener).toHaveFocus()
  })

  it('says why no regression test was generated', async () => {
    serve([report([entry('trap')])], async () => ({
      ...draftBody,
      regressionTest: null,
      regressionTestProblem: { code: 'cli-not-built', message: 'The TabQuest CLI is not built' },
    }))
    const user = userEvent.setup()
    render(<App />)
    await user.click(await screen.findByRole('button', { name: /^Draft fix/ }))
    const dialog = await screen.findByRole('dialog')
    expect(await within(dialog).findByText(/not generated: The TabQuest CLI is not built/)).toBeInTheDocument()
  })
})


// v1.11 (issue #36), Requirement 43.3: the regression test text is in the dialog, ready to save.
describe('Requirement 43.3: the regression test source', () => {
  const source = "import { expect, test } from '@playwright/test';\ntest('trap', async () => {});\n"
  const label = 'Regression test: save as tests/generated/cursed-checkout.spec.ts in your TabQuest checkout'

  it('shows the source in a read-only field reached by Tab', async () => {
    serve([report([entry('trap')])], async () => ({ ...draftBody, regressionTest: { ...draftBody.regressionTest!, source } }))
    const user = userEvent.setup()
    render(<App />)
    await user.click(await screen.findByRole('button', { name: /^Draft fix: trap/ }))
    const dialog = await screen.findByRole('dialog')
    const field = (await within(dialog).findByLabelText(label)) as HTMLTextAreaElement
    expect(field.tagName).toBe('TEXTAREA')
    expect(field).toHaveAttribute('readonly')
    expect(field.value).toBe(source)
    for (let i = 0; i < 10 && document.activeElement !== field; i++) await user.tab()
    expect(field).toHaveFocus()
  })

  it('shows the reason instead when the source is left out', async () => {
    serve([report([entry('trap')])], async () => ({
      ...draftBody,
      regressionTest: { ...draftBody.regressionTest!, sourceProblem: 'the spec is too large to show here (over 64 KiB)' },
    }))
    const user = userEvent.setup()
    render(<App />)
    await user.click(await screen.findByRole('button', { name: /^Draft fix: trap/ }))
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByLabelText('Fix draft (Markdown)')
    expect(within(dialog).queryByLabelText(label)).toBeNull()
    expect(dialog).toHaveTextContent('too large to show here')
  })
})
