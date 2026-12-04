import { render, screen } from '@testing-library/react'
import { describe, it, expect, beforeEach } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'
import { formatTime, historyLine } from '../src/roomModel'
import type { HistoryEntry, Report } from '../src/roomModel'

// v1.13.2 (issue #52): run times are shown as `YYYY-MM-DD HH:MM:SS UTC` (Requirement 46, Property 43).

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

const RUNS = 200
const pad = (n: number, w = 2): string => String(n).padStart(w, '0')
const SHOWN = /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} UTC$/
const MS_1970 = 0
const MS_2100 = Date.UTC(2100, 0, 1)

/** The oracle, written from Requirement 46.1: the UTC fields of the instant, to the second. */
function expectedShown(instantMs: number): string {
  const d = new Date(Math.floor(instantMs / 1000) * 1000)
  return (
    `${pad(d.getUTCFullYear(), 4)}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ` +
    `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())} UTC`
  )
}

/** The ISO string of an instant written in a given offset (in minutes), with `digits` fraction digits. */
function isoIn(instantMs: number, offsetMin: number, digits: number, next: () => number): string {
  const local = new Date(instantMs + offsetMin * 60000)
  let frac = pad(local.getUTCMilliseconds(), 3)
  while (frac.length < digits) frac += String(Math.floor(next() * 10))
  frac = frac.slice(0, digits)
  const sign = offsetMin < 0 ? '-' : '+'
  const abs = Math.abs(offsetMin)
  const zone = offsetMin === 0 && next() < 0.5 ? 'Z' : `${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`
  return (
    `${pad(local.getUTCFullYear(), 4)}-${pad(local.getUTCMonth() + 1)}-${pad(local.getUTCDate())}` +
    `T${pad(local.getUTCHours())}:${pad(local.getUTCMinutes())}:${pad(local.getUTCSeconds())}` +
    (digits > 0 ? `.${frac}` : '') +
    zone
  )
}

describe('Property 43: a run time is the same instant, written in UTC to the second', () => {
  it('shows any stored-form time as its UTC fields', () => {
    const next = rng(43)
    for (let i = 0; i < RUNS; i++) {
      // Keep the local wall clock inside 1970-2099 too, so the input year has four digits.
      const instant = MS_1970 + 15 * 3600000 + Math.floor(next() * (MS_2100 - MS_1970 - 30 * 3600000))
      const offsetMin = next() < 0.3 ? 0 : Math.floor(next() * (2 * 14 * 60 + 1)) - 14 * 60
      const digits = Math.floor(next() * 7)
      const iso = isoIn(instant, offsetMin, digits, next)
      const shown = formatTime(iso)
      expect(shown, iso).toBe(expectedShown(instant))
      expect(shown, iso).toMatch(SHOWN)
    }
  })

  it('shows any other string unchanged', () => {
    const next = rng(4343)
    const broken: Array<(iso: string) => string> = [
      (s) => s.replace(/:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$/, '$2'), // no seconds
      (s) => s.replace('T', ' '),
      (s) => s.replace(/(Z|[+-]\d{2}:\d{2})$/, ''), // no offset
      (s) => s.replace(/^(\d{4})-\d{2}/, '$1-13'),
      (s) => s.replace(/^(\d{4}-\d{2})-\d{2}/, '$1-32'),
      (s) => s.replace(/T\d{2}/, 'T24'),
      (s) => s.replace(/T(\d{2}):\d{2}/, 'T$1:60'),
      (s) => s.replace(/T(\d{2}:\d{2}):\d{2}/, 'T$1:60'),
      (s) => s.replace(/(Z|[+-]\d{2}:\d{2})$/, '+15:00'),
      (s) => s.replace(/(Z|[+-]\d{2}:\d{2})$/, '+01:60'),
      (s) => ` ${s}`,
      (s) => `${s}x`,
      (s) => s.replace(/^\d{4}/, '20'),
    ]
    for (let i = 0; i < RUNS; i++) {
      const instant = 15 * 3600000 + Math.floor(next() * (MS_2100 - 30 * 3600000))
      const iso = isoIn(instant, 0, Math.floor(next() * 7), next)
      const bad = broken[i % broken.length](iso)
      expect(bad).not.toBe(iso)
      expect(formatTime(bad), bad).toBe(bad)
    }
    for (const s of ['', 'never', 'yesterday', '2026-02-30T10:00:00Z', '2027-02-29T10:00:00Z', 'NaN']) {
      expect(formatTime(s), s).toBe(s)
    }
  })
})

describe('Requirement 46: examples', () => {
  it('converts the stored form and offsets', () => {
    expect(formatTime('2026-12-04T01:31:13.480005Z')).toBe('2026-12-04 01:31:13 UTC')
    expect(formatTime('2026-12-04T01:31:13Z')).toBe('2026-12-04 01:31:13 UTC')
    expect(formatTime('2026-12-03T20:31:13.999-05:00')).toBe('2026-12-04 01:31:13 UTC')
    expect(formatTime('2026-01-01T00:30:00+01:00')).toBe('2025-12-31 23:30:00 UTC')
    expect(formatTime('2028-02-29T12:00:00Z')).toBe('2028-02-29 12:00:00 UTC')
    expect(formatTime('2000-02-29T12:00:00Z')).toBe('2000-02-29 12:00:00 UTC')
    expect(formatTime('1900-02-29T12:00:00Z')).toBe('1900-02-29T12:00:00Z')
    expect(formatTime('2100-02-29T12:00:00Z')).toBe('2100-02-29T12:00:00Z')
    expect(formatTime('0050-06-01T12:00:00Z')).toBe('0050-06-01 12:00:00 UTC')
    expect(formatTime('0000-01-01T00:30:00+01:00')).toBe('0000-01-01T00:30:00+01:00')
    expect(formatTime(null)).toBe('never')
  })
})

const okState = { targetCount: 1, tabquestHomeSource: 'environment', cliFound: true, latestRunAt: null }
const STORED = '2026-12-04T01:31:13.480005Z'

function report(over: Partial<Report> = {}): Report {
  const history: HistoryEntry[] = [
    { runId: 'r-1', startedAt: STORED, status: 'trap', exitCode: 1, findingCount: 1, change: { baseline: true, new: 1, fixed: 0, unchanged: 0, unseen: 0 } },
  ]
  return {
    targetId: 't-1',
    url: 'https://example.test/checkout',
    taskLabel: 'cursed-checkout',
    verdict: { status: 'trap', findings: [] },
    latestRunAt: STORED,
    runId: 'r-1',
    diff: { hasPreviousRun: false, baseline: true, entries: [] },
    counts: { new: 0, fixed: 0, unchanged: 0 },
    history,
    ...over,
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

describe('Requirement 46.3/46.4: the page shows readable times', () => {
  it('puts the time in a <time> element in the room and the table, and in the history line', async () => {
    serve([report()])
    const { container } = render(<App />)
    await screen.findByText('Patrol all targets')
    await screen.findByText('Latest run:', { exact: false })
    const times = Array.from(container.querySelectorAll('time'))
    expect(times.map((t) => [t.getAttribute('datetime'), t.textContent])).toEqual([
      [STORED, '2026-12-04 01:31:13 UTC'],
      [STORED, '2026-12-04 01:31:13 UTC'],
    ])
    expect(container.querySelector('.room-time')?.textContent).toBe('Latest run: 2026-12-04 01:31:13 UTC')
    expect(container.querySelector('.text-table time')).not.toBeNull()
    expect(container.textContent).not.toContain('480005')
    expect(historyLine(report().history![0])).toBe('2026-12-04 01:31:13 UTC: No keyboard exit (baseline)')
  })

  it('shows never, with no <time> element, for a Target that never ran', async () => {
    serve([report({ verdict: { status: 'not-run', findings: [] }, runId: null, latestRunAt: null, diff: null, history: [] })])
    const { container } = render(<App />)
    await screen.findByText('Patrol all targets')
    await screen.findByText('Latest run: never')
    expect(container.querySelector('time')).toBeNull()
    expect(container.querySelector('.text-table tbody td:last-child')?.textContent).toBe('never')
  })
})
