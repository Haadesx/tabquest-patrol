import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, beforeEach } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'
import { errorField, removeButtonText, targetRequest } from '../src/roomModel'
import type { Report, TaskMode } from '../src/roomModel'

// v1.5 (issue #16): add and remove Targets on the Patrol log page (Requirements 31-33).

/** A small seeded generator (mulberry32), so the 200 cases are the same on every run. */
function rng(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}
const PIECES = [' ', '\t', '\n', '\r', '\u00a0', 'a', 'Z', '0', '/', ':', '"', "'", '{', 'h\u00e9', '\u0119', 'https://x.test/', 'C:\\t\\a.task.json']

function text(next: () => number): string {
  const n = Math.floor(next() * 8)
  let s = ''
  for (let i = 0; i < n; i++) s += PIECES[Math.floor(next() * PIECES.length)]
  return s
}

const RUNS = 200

describe('Property 34: the form sends exactly the chosen field, trimmed', () => {
  it(`holds for ${RUNS} generated inputs`, () => {
    const next = rng(34)
    let sent = 0
    for (let i = 0; i < RUNS; i++) {
      const url = text(next)
      const value = text(next)
      const mode: TaskMode = next() < 0.5 ? 'goal' : 'path'
      const req = targetRequest(url, mode, value)
      // The oracle is written from Requirement 31.2/31.3, not from the implementation.
      const u = url.trim()
      const v = value.trim()
      if (u === '') {
        expect(req).toEqual({ ok: false, field: 'url', message: 'URL is required.' })
      } else if (v === '') {
        expect(req).toEqual({
          ok: false,
          field: 'value',
          message: mode === 'goal' ? 'Goal text is required.' : 'Task file path is required.',
        })
      } else {
        sent++
        const key = mode === 'goal' ? 'goalText' : 'taskPath'
        expect(req.ok).toBe(true)
        if (req.ok) {
          expect(Object.keys(req.body).sort()).toEqual([key, 'url'].sort())
          expect(req.body).toEqual({ url: u, [key]: v })
        }
      }
    }
    // The generator must reach all three branches often enough to mean something.
    expect(sent).toBeGreaterThan(40)
  })
})

describe('errorField', () => {
  it('points at the URL only for a url error, else at the value field', () => {
    const err = (field: string): Error =>
      new Error(`API 400: ${JSON.stringify({ error: { code: 'validation', message: `${field}: bad`, field } })}`)
    expect(errorField(err('url'))).toBe('url')
    expect(errorField(err('taskPath'))).toBe('value')
    expect(errorField(err('goal.text'))).toBe('value')
    expect(errorField(new Error('API 500: not json'))).toBe('value')
    expect(errorField(new Error('boom'))).toBe('value')
  })
})

function report(id: string, extra: Partial<Report> = {}): Report {
  return {
    targetId: id,
    url: 'https://x.test/',
    taskLabel: id,
    verdict: { status: 'completed', findings: [] },
    latestRunAt: '2026-01-01T00:00:00Z',
    runId: 'r-1',
    diff: null,
    counts: { new: 0, fixed: 0, unchanged: 0 },
    ...extra,
  }
}

const okState = { targetCount: 1, tabquestHomeSource: 'environment', cliFound: true, latestRunAt: null }

let current: Report[] = []
function serve(reports: Report[]): void {
  current = reports
  mockApi.get.mockImplementation(async (path: string) => {
    if (path.endsWith('/targets')) return { targets: current.map((r) => ({ targetId: r.targetId, url: r.url })) }
    if (path.endsWith('/report')) return { reports: current }
    return okState
  })
}

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
  mockApi.del.mockReset()
})

async function form(): Promise<HTMLElement> {
  return screen.findByRole('region', { name: 'Add a Target' })
}

describe('Add a Target form (Requirement 31)', () => {
  it('has labelled fields and a radio choice, also on an empty page', async () => {
    serve([])
    render(<App />)
    const f = await form()
    expect(within(f).getByLabelText('Page URL (http or https)')).toBeInTheDocument()
    expect(within(f).getByRole('radio', { name: 'Goal text (Patrol writes the task)' })).toBeChecked()
    expect(within(f).getByRole('radio', { name: 'Task file path' })).not.toBeChecked()
    expect(within(f).getByLabelText('Goal text the page must show')).toBeInTheDocument()
    expect(screen.getByText(/Add a Target form below/)).toBeInTheDocument()
    expect(screen.getByText(/patrol_add_target/)).toBeInTheDocument()
  })

  it('sends a goal Target, trimmed, then clears the fields and announces it', async () => {
    const user = userEvent.setup()
    serve([])
    mockApi.post.mockImplementation(async () => {
      current = [report('t-new')]
      return { targetId: 't-new' }
    })
    render(<App />)
    const f = await form()
    await user.type(within(f).getByLabelText('Page URL (http or https)'), '  https://x.test/  ')
    await user.type(within(f).getByLabelText('Goal text the page must show'), ' Order placed ')
    await user.click(within(f).getByRole('button', { name: 'Add Target' }))
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Target added: https://x.test/.'))
    expect(mockApi.post).toHaveBeenCalledWith('/api/apps/tabquest-patrol/targets', {
      url: 'https://x.test/',
      goalText: 'Order placed',
    })
    expect(within(f).getByLabelText('Page URL (http or https)')).toHaveValue('')
    expect(within(f).getByLabelText('Goal text the page must show')).toHaveValue('')
    expect(await screen.findByRole('button', { name: 'Patrol t-new on https://x.test/' })).toBeInTheDocument()
  })

  it('sends a task file path when that choice is picked by keyboard', async () => {
    const user = userEvent.setup()
    serve([])
    mockApi.post.mockResolvedValue({ targetId: 't-1' })
    render(<App />)
    const f = await form()
    await user.type(within(f).getByLabelText('Page URL (http or https)'), 'https://x.test/')
    await user.tab()
    expect(within(f).getByRole('radio', { name: 'Goal text (Patrol writes the task)' })).toHaveFocus()
    await user.keyboard('{ArrowRight}')
    expect(within(f).getByRole('radio', { name: 'Task file path' })).toBeChecked()
    await user.tab()
    expect(within(f).getByLabelText('Path to a .task.json file on the gateway machine')).toHaveFocus()
    await user.keyboard('C:/tq/tasks/a.task.json{Enter}')
    await waitFor(() =>
      expect(mockApi.post).toHaveBeenCalledWith('/api/apps/tabquest-patrol/targets', {
        url: 'https://x.test/',
        taskPath: 'C:/tq/tasks/a.task.json',
      }),
    )
  })

  it.each([
    ['', 'Order placed', 'Page URL (http or https)', 'URL is required.'],
    ['https://x.test/', '   ', 'Goal text the page must show', 'Goal text is required.'],
  ])('sends nothing for url %j and value %j, and focuses the empty field', async (url, value, label, message) => {
    const user = userEvent.setup()
    serve([])
    render(<App />)
    const f = await form()
    if (url) await user.type(within(f).getByLabelText('Page URL (http or https)'), url)
    await user.type(within(f).getByLabelText('Goal text the page must show'), value)
    await user.click(within(f).getByRole('button', { name: 'Add Target' }))
    const field = within(f).getByLabelText(label)
    expect(within(f).getByRole('alert')).toHaveTextContent(message)
    expect(field).toHaveFocus()
    expect(field).toHaveAttribute('aria-invalid', 'true')
    // in goal mode the URL hint is part of the description too (Requirement 42.3)
    expect(field).toHaveAccessibleDescription(expect.stringContaining(message))
    expect(mockApi.post).not.toHaveBeenCalled()
  })

  it.each([
    ['url', 'url: must be an http or https URL', 'Page URL (http or https)'],
    ['taskPath', 'taskPath: must be an existing regular file', 'Goal text the page must show'],
  ])('shows a refused %s as a sentence, keeps the input and focuses that field', async (field, message, label) => {
    const user = userEvent.setup()
    serve([])
    mockApi.post.mockRejectedValue(new Error(`API 400: ${JSON.stringify({ error: { code: 'validation', message, field } })}`))
    render(<App />)
    const f = await form()
    await user.type(within(f).getByLabelText('Page URL (http or https)'), 'ftp://x.test/')
    await user.type(within(f).getByLabelText('Goal text the page must show'), 'Done')
    await user.click(within(f).getByRole('button', { name: 'Add Target' }))
    expect(await within(f).findByRole('alert')).toHaveTextContent(message)
    expect(within(f).getByRole('alert').textContent).not.toContain('API 400')
    expect(within(f).getByLabelText(label)).toHaveFocus()
    expect(within(f).getByLabelText('Page URL (http or https)')).toHaveValue('ftp://x.test/')
    expect(within(f).getByLabelText('Goal text the page must show')).toHaveValue('Done')
  })

  it('disables Add Target while a patrol runs', async () => {
    const user = userEvent.setup()
    serve([report('t-a')])
    let finish: () => void = () => {}
    mockApi.post.mockImplementation(() => new Promise((resolve) => (finish = () => resolve({ results: [] }))))
    render(<App />)
    await user.click(await screen.findByRole('button', { name: 'Patrol all targets' }))
    expect(within(await form()).getByRole('button', { name: 'Add Target' })).toHaveAttribute('aria-disabled', 'true')
    finish()
    await waitFor(() => expect(within(screen.getByRole('region', { name: 'Add a Target' })).getByRole('button', { name: 'Add Target' })).not.toHaveAttribute('aria-disabled'))
  })
})

function confirmation(): HTMLElement {
  return screen.getByRole('group', { name: /and its runs\?$/ })
}

describe('Remove a Target (Requirement 32)', () => {
  it('gives two Targets on one URL different Remove names', async () => {
    serve([report('cursed-checkout'), report('haunted-settings')])
    render(<App />)
    expect(await screen.findByRole('button', { name: 'Remove https://x.test/ (cursed-checkout)' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Remove https://x.test/ (haunted-settings)' })).toBeInTheDocument()
    expect(removeButtonText({ url: 'https://x.test/' })).toBe('Remove https://x.test/')
  })

  it('asks first, focuses Keep, and Keep or Escape return focus without a request', async () => {
    const user = userEvent.setup()
    serve([report('t-a'), report('t-b')])
    render(<App />)
    const opener = await screen.findByRole('button', { name: 'Remove https://x.test/ (t-a)' })
    await user.click(opener)
    const group = screen.getByRole('group', { name: 'Remove https://x.test/ (t-a) and its runs?' })
    expect(within(group).getByRole('button', { name: 'Keep' })).toHaveFocus()
    expect(screen.getAllByRole('group', { name: /and its runs\?$/ })).toHaveLength(1)
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('group', { name: /and its runs\?$/ })).not.toBeInTheDocument()
    expect(opener).toHaveFocus()
    await user.keyboard('{Enter}')
    await user.click(within(confirmation()).getByRole('button', { name: 'Keep' }))
    expect(screen.queryByRole('group', { name: /and its runs\?$/ })).not.toBeInTheDocument()
    expect(opener).toHaveFocus()
    expect(mockApi.del).not.toHaveBeenCalled()
  })

  it('removes with an encoded DELETE, refreshes, announces and focuses the heading', async () => {
    const user = userEvent.setup()
    serve([report('t-a&b'), report('t-c')])
    mockApi.del.mockImplementation(async () => {
      current = [report('t-c')]
      return { removed: 't-a&b' }
    })
    render(<App />)
    await user.click(await screen.findByRole('button', { name: 'Remove https://x.test/ (t-a&b)' }))
    await user.click(within(confirmation()).getByRole('button', { name: 'Remove' }))
    await waitFor(() => expect(screen.getByRole('heading', { level: 1, name: 'Patrol log' })).toHaveFocus())
    expect(mockApi.del).toHaveBeenCalledWith('/api/apps/tabquest-patrol/targets?targetId=t-a%26b')
    expect(screen.getByRole('status')).toHaveTextContent('Removed https://x.test/ (t-a&b).')
    expect(screen.queryByRole('button', { name: 'Remove https://x.test/ (t-a&b)' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Remove https://x.test/ (t-c)' })).toBeInTheDocument()
  })

  it('shows a refused removal as a sentence naming the Target and returns focus', async () => {
    const user = userEvent.setup()
    serve([report('t-a')])
    const body = JSON.stringify({ error: { code: 'busy', message: 'a run for target t-a is already in progress' } })
    mockApi.del.mockRejectedValue(new Error(`API 409: ${body}`))
    render(<App />)
    const opener = await screen.findByRole('button', { name: 'Remove https://x.test/ (t-a)' })
    await user.click(opener)
    await user.click(within(confirmation()).getByRole('button', { name: 'Remove' }))
    expect(await screen.findByText('A patrol of https://x.test/ (t-a) is already running. Wait for it to finish.')).toBeInTheDocument()
    await waitFor(() => expect(opener).toHaveFocus())
    expect(screen.queryByRole('group', { name: /and its runs\?$/ })).not.toBeInTheDocument()
  })

  it('disables Remove while a patrol runs', async () => {
    const user = userEvent.setup()
    serve([report('t-a')])
    mockApi.post.mockImplementation(() => new Promise(() => {}))
    render(<App />)
    await user.click(await screen.findByRole('button', { name: 'Patrol all targets' }))
    expect(screen.getByRole('button', { name: 'Remove https://x.test/ (t-a)' })).toHaveAttribute('aria-disabled', 'true')
  })
})

describe('Requirement 34: a busy button keeps focus', () => {
  function pending(): { finish: () => void } {
    const ctl = { finish: () => {} }
    mockApi.post.mockImplementation(() => new Promise((resolve) => (ctl.finish = () => resolve({ results: [] }))))
    return ctl
  }

  it.each([['Patrol all targets'], ['Patrol t-a on https://x.test/']])(
    '%s stays focused and inert while the patrol runs, and no button gets disabled',
    async (name) => {
      const user = userEvent.setup()
      serve([report('t-a')])
      const ctl = pending()
      render(<App />)
      const button = await screen.findByRole('button', { name })
      button.focus()
      await user.keyboard('{Enter}')
      expect(button).toHaveFocus()
      expect(button).toHaveAttribute('aria-disabled', 'true')
      expect(button).not.toBeDisabled()
      expect(screen.getAllByRole('button').filter((b) => (b as HTMLButtonElement).disabled)).toEqual([])
      await user.keyboard('{Enter}')
      expect(mockApi.post).toHaveBeenCalledTimes(1)
      ctl.finish()
      await waitFor(() => expect(button).not.toHaveAttribute('aria-disabled'))
      expect(button).toHaveFocus()
    },
  )

  it('Add Target stays focused and sends once while the add runs', async () => {
    const user = userEvent.setup()
    serve([])
    const ctl = { finish: () => {} }
    mockApi.post.mockImplementation(() => new Promise((resolve) => (ctl.finish = () => resolve({ targetId: 't-1' }))))
    render(<App />)
    const f = await form()
    await user.type(within(f).getByLabelText('Page URL (http or https)'), 'https://x.test/')
    await user.type(within(f).getByLabelText('Goal text the page must show'), 'Done')
    const add = within(f).getByRole('button', { name: 'Add Target' })
    add.focus()
    await user.keyboard('{Enter}')
    expect(add).toHaveFocus()
    expect(add).toHaveAttribute('aria-disabled', 'true')
    expect(add).not.toBeDisabled()
    await user.keyboard('{Enter}')
    expect(mockApi.post).toHaveBeenCalledTimes(1)
    ctl.finish()
    await waitFor(() => expect(add).not.toHaveAttribute('aria-disabled'))
    expect(add).toHaveFocus()
  })

  it('the confirmation Remove stays focused and sends once while the removal runs', async () => {
    const user = userEvent.setup()
    serve([report('t-a')])
    mockApi.del.mockImplementation(() => new Promise(() => {}))
    render(<App />)
    await user.click(await screen.findByRole('button', { name: 'Remove https://x.test/ (t-a)' }))
    const confirm = within(confirmation()).getByRole('button', { name: 'Remove' })
    confirm.focus()
    await user.keyboard('{Enter}')
    expect(confirm).toHaveFocus()
    expect(confirm).toHaveAttribute('aria-disabled', 'true')
    expect(confirm).not.toBeDisabled()
    expect(within(confirmation()).getByRole('button', { name: 'Keep' })).toHaveAttribute('aria-disabled', 'true')
    await user.keyboard('{Enter}')
    expect(mockApi.del).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('button', { name: 'Patrol all targets' })).toHaveAttribute('aria-disabled', 'true')
  })

  it('Save TABQUEST_HOME stays focusable and sends once while saving', async () => {
    const user = userEvent.setup()
    mockApi.get.mockImplementation(async (path: string) => {
      if (path.endsWith('/targets')) return { targets: [] }
      if (path.endsWith('/report')) return { reports: [] }
      return { targetCount: 0, tabquestHomeSource: 'unset', cliFound: false, latestRunAt: null }
    })
    mockApi.post.mockImplementation(() => new Promise(() => {}))
    render(<App />)
    await user.type(await screen.findByLabelText('Path to a built TabQuest checkout (TABQUEST_HOME)'), 'C:/tq')
    const save = screen.getByRole('button', { name: 'Save TABQUEST_HOME' })
    save.focus()
    await user.keyboard('{Enter}')
    expect(save).toHaveFocus()
    expect(save).toHaveAttribute('aria-disabled', 'true')
    expect(save).not.toBeDisabled()
    await user.keyboard('{Enter}')
    expect(mockApi.post).toHaveBeenCalledTimes(1)
  })
})
describe('Requirement 35: the page root does not shrink in the host flex column', () => {
  it('sets flex-shrink: 0 on the .patrol rule', () => {
    const css = readFileSync(join(__dirname, '../src/styles.css'), 'utf8')
    const rule = /(^|\n)\.patrol \{([^}]*)\}/.exec(css)
    expect(rule).not.toBeNull()
    expect(rule?.[2]).toMatch(/(^|\n)\s*flex-shrink: 0;/)
  })
})