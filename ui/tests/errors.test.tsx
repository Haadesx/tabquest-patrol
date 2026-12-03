import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, beforeEach } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'
import { draftFixName, findingText, readableError } from '../src/roomModel'
import type { Report } from '../src/roomModel'

// v1.4 (issue #13): failure messages read as sentences, not as the SDK's raw "API <status>: <json>".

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
const ALPHABET = ['a', 'Z', '0', ' ', '"', "'", '{', '}', '[', ']', ':', ',', '\\', '\n', 'é', '👻', 'API 500: ', 'error']

function text(next: () => number, min = 1): string {
  const n = min + Math.floor(next() * 24)
  let s = ''
  for (let i = 0; i < n; i++) s += ALPHABET[Math.floor(next() * ALPHABET.length)]
  return s
}

const RUNS = 200

describe('Property 32: a route error reads as its message', () => {
  it(`holds for ${RUNS} generated route errors`, () => {
    const next = rng(32)
    const codes = ['validation', 'not-found', 'storage', 'cli-not-built', 'no-trace', 'timeout', 'codegen-failed']
    for (let i = 0; i < RUNS; i++) {
      const status = 400 + Math.floor(next() * 200)
      const code = codes[Math.floor(next() * codes.length)]
      const message = text(next).trim() || 'x'
      const body = JSON.stringify({ error: { code, message } })
      const shown = readableError(new Error(`API ${status}: ${body}`), 'fallback')
      expect(shown).toBe(message)
      expect(shown.includes(body)).toBe(false)
    }
  })

  it('gives the gateway error with its status', () => {
    expect(readableError(new Error('API 403: {"error": "Token required", "code": "forbidden"}'), 'f')).toBe(
      'Token required (HTTP 403)',
    )
  })

  it('strips the prefix from a body that is not JSON, and falls back when there is no text', () => {
    expect(readableError(new Error('API 502: Bad Gateway'), 'f')).toBe('Bad Gateway')
    expect(readableError(new Error('API 504: '), 'f')).toBe('HTTP 504')
    expect(readableError(new Error('API 500: {"other": 1}'), 'f')).toBe('The request failed (HTTP 500).')
    expect(readableError(new Error(''), 'The patrol failed.')).toBe('The patrol failed.')
    expect(readableError('not an error', 'f')).toBe('not an error')
    expect(readableError(undefined, 'f')).toBe('f')
    expect(readableError(new Error('boom'), 'f')).toBe('boom')
  })

  it('names a busy Target by its task and URL', () => {
    const body = JSON.stringify({ error: { code: 'busy', message: 'a run for target t-abc is already in progress' } })
    expect(readableError(new Error(`API 409: ${body}`), 'f', { 't-abc': 'https://x.test/ (cursed-checkout)' })).toBe(
      'A patrol of https://x.test/ (cursed-checkout) is already running. Wait for it to finish.',
    )
    expect(readableError(new Error(`API 409: ${body}`), 'f')).toBe('a run for target t-abc is already in progress')
  })
})

describe('wording and names (Requirement 30)', () => {
  it('describes a finding with and without a container', () => {
    expect(findingText({ kind: 'trap', container: 'Join the Coven' })).toBe('trap in Join the Coven')
    expect(findingText({ kind: 'blocked', container: null })).toBe('blocked, no container')
  })

  it('gives two Targets on one URL different Draft fix names', () => {
    const f = { kind: 'trap', container: 'Join the Coven' }
    const a = draftFixName({ url: 'https://h.test/', taskLabel: 'cursed-checkout' }, f)
    const b = draftFixName({ url: 'https://h.test/', taskLabel: 'cursed-checkout-again' }, f)
    expect(a).toBe('Draft fix: trap in Join the Coven (https://h.test/ (cursed-checkout))')
    expect(a).not.toBe(b)
  })
})

const okState = { targetCount: 1, tabquestHomeSource: 'environment', cliFound: true, latestRunAt: null }

function report(): Report {
  return {
    targetId: 't-abc',
    url: 'https://h.test/',
    taskLabel: 'cursed-checkout',
    verdict: { status: 'completed', findings: [] },
    latestRunAt: '2026-01-01T00:00:00Z',
    runId: 'r-1',
    diff: null,
    counts: { new: 0, fixed: 0, unchanged: 0 },
  }
}

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
})

describe('the page', () => {
  it('shows a load failure as its message, not as JSON', async () => {
    const body = '{"error": {"code": "storage", "message": "store: store file is not readable JSON (JSONDecodeError)", "field": "store"}}'
    mockApi.get.mockRejectedValue(new Error(`API 500: ${body}`))
    render(<App />)
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('store: store file is not readable JSON (JSONDecodeError)')
    expect(alert.textContent).not.toContain('{')
    expect(alert.textContent).not.toContain('API 500')
  })

  it('names the Target when a run is refused as busy', async () => {
    mockApi.get.mockImplementation(async (path: string) => {
      if (path.endsWith('/targets')) return { targets: [{ targetId: 't-abc', url: 'https://h.test/' }] }
      if (path.endsWith('/report')) return { reports: [report()] }
      return okState
    })
    mockApi.post.mockRejectedValue(
      new Error('API 409: {"error": {"code": "busy", "message": "a run for target t-abc is already in progress"}}'),
    )
    render(<App />)
    await userEvent.click(await screen.findByRole('button', { name: 'Patrol cursed-checkout on https://h.test/' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'A patrol of https://h.test/ (cursed-checkout) is already running. Wait for it to finish.',
    )
  })

  it('says the setup problem once', async () => {
    const message = 'TABQUEST_HOME is not set. Set it to a built TabQuest checkout through the state route.'
    mockApi.get.mockImplementation(async (path: string) => {
      if (path.endsWith('/targets')) return { targets: [] }
      if (path.endsWith('/report')) return { reports: [] }
      return { targetCount: 0, tabquestHomeSource: 'unset', cliFound: false, latestRunAt: null, cliProblem: { code: 'tabquest-home-unset', message } }
    })
    render(<App />)
    const heading = await screen.findByRole('heading', { name: 'Set up the TabQuest CLI' })
    const panel = heading.closest('section') as HTMLElement
    await waitFor(() => expect(panel.textContent?.split('TABQUEST_HOME is not set.').length).toBe(2))
  })

  it('tells how to add a Target in the empty state', async () => {
    mockApi.get.mockImplementation(async (path: string) => {
      if (path.endsWith('/targets')) return { targets: [] }
      if (path.endsWith('/report')) return { reports: [] }
      return { ...okState, targetCount: 0 }
    })
    render(<App />)
    const empty = await screen.findByText(/halls are empty/)
    const text = empty.closest('section')?.textContent ?? ''
    expect(text).toContain('patrol_add_target')
    expect(text).toContain('asks for your approval')
    expect(text).not.toContain('calls the targets route')
  })
})
