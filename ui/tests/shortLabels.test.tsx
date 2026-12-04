import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, beforeEach } from 'vitest'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'
import type { Report } from '../src/roomModel'

// v1.13.3 (phase 3, task 3): short visible button labels (Requirement 47, Property 44) and the
// contrast of the room card colours (design note, v1.13.3).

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

// Written from the spec (Requirements 7.4, 18 and 20), not read from Patrol code.
const LABELS: Record<string, string> = {
  trap: 'No keyboard exit',
  blocked: 'Blocked',
  'intentional-loop': 'Warded loop',
  completed: 'Goal reached',
  'focus-lost': 'Focus lost',
  inconclusive: 'Inconclusive',
  error: 'Patrol error',
  'not-run': 'Not yet patrolled',
}
const STATUSES = Object.keys(LABELS)
const HOSTS = ['haadesx.github.io', '127.0.0.1', 'localhost', 'shop.example.test', 'a.b.c.test']
const WORDS = ['fixtures', 'Kiroween26', 'cursed-checkout', 'a_b', 'x', 'checkout', '2026']
const TASK_CHARS = 'abcdefghijklmnopqrstuvwxyz0123456789-'

function pick<T>(next: () => number, xs: readonly T[]): T {
  return xs[Math.floor(next() * xs.length)]
}

function genUrl(next: () => number): string {
  const scheme = next() < 0.5 ? 'https' : next() < 0.5 ? 'http' : 'HTTPS'
  const port = next() < 0.3 ? `:${1 + Math.floor(next() * 65535)}` : ''
  const depth = Math.floor(next() * 4)
  const path = Array.from({ length: depth }, () => pick(next, WORDS)).join('/')
  const slash = depth === 0 || next() < 0.5 ? '/' : ''
  const query = next() < 0.2 ? `?fixed=${Math.floor(next() * 9)}` : ''
  const hash = next() < 0.1 ? '#main' : ''
  return `${scheme}://${pick(next, HOSTS)}${port}/${path}${depth ? slash : ''}${query}${hash}`
}

function genTask(next: () => number): string | undefined {
  const r = next()
  if (r < 0.15) return undefined
  if (r < 0.25) return ''
  const n = 1 + Math.floor(next() * 20)
  return Array.from({ length: n }, () => pick(next, TASK_CHARS.split(''))).join('')
}

function report(i: number, url: string, task: string | undefined, status: string): Report {
  return {
    targetId: `t-${i}`,
    url,
    ...(task !== undefined ? { taskLabel: task } : {}),
    verdict: { status, findings: [] },
    latestRunAt: status === 'not-run' ? null : '2026-12-04T05:04:07.123456Z',
    runId: status === 'not-run' ? null : `r-${i}`,
    diff: { hasPreviousRun: false, baseline: true, entries: [] },
    counts: { new: 0, fixed: 0, unchanged: 0 },
  } as Report
}

function serve(reports: Report[]): void {
  mockApi.get.mockImplementation(async (path: string) => {
    if (path.endsWith('/targets')) return { targets: reports.map((r) => ({ targetId: r.targetId, url: r.url, taskLabel: r.taskLabel })) }
    if (path.endsWith('/report')) return { reports }
    return { targetCount: reports.length, tabquestHomeSource: 'state', cliFound: true, latestRunAt: null }
  })
  mockApi.post.mockResolvedValue({ results: [] })
}

/** The text runs a button paints: its text nodes outside aria-hidden subtrees, trimmed, non-empty. */
function visibleRuns(el: Element): string[] {
  const out: string[] = []
  const walk = (n: Node): void => {
    if (n.nodeType === Node.TEXT_NODE) {
      const t = (n.textContent ?? '').replace(/\s+/g, ' ').trim()
      if (t) out.push(t)
      return
    }
    if (n instanceof Element && n.getAttribute('aria-hidden') === 'true') return
    n.childNodes.forEach(walk)
  }
  walk(el)
  return out
}

/** The accessible name of a button with no aria-labelledby: aria-label, else its text. */
function accName(el: Element): string {
  return (el.getAttribute('aria-label') ?? el.textContent ?? '').replace(/\s+/g, ' ').trim()
}

/** Every run appears in the name, in the order painted (WCAG 2.5.3, Requirement 47.4). */
function runsInName(runs: string[], name: string): boolean {
  let from = 0
  for (const r of runs) {
    const at = name.indexOf(r, from)
    if (at < 0) return false
    from = at + r.length
  }
  return true
}

const named = (url: string, task: string | undefined): string => (task ? `${url} (${task})` : url)

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
})

describe('Property 44: visible button text is in the accessible name and never repeats a full URL', () => {
  it(`holds for ${RUNS} seeded pages`, async () => {
    const next = rng(47)
    for (let run = 0; run < RUNS; run++) {
      const n = 1 + Math.floor(next() * 5)
      const reports = Array.from({ length: n }, (_, i) => report(i, genUrl(next), genTask(next), pick(next, STATUSES)))
      serve(reports)
      const { container } = render(<App />)
      await waitFor(() => expect(screen.getByText('Text version of the rooms')).toBeInTheDocument())
      const urls = reports.map((r) => r.url)
      const ctx = `case ${run}: ${JSON.stringify(reports.map((r) => [r.url, r.taskLabel, r.verdict.status]))}`

      for (const b of Array.from(container.querySelectorAll('button'))) {
        const runs = visibleRuns(b)
        const name = accName(b)
        expect(runsInName(runs, name), `${ctx}: "${runs.join(' | ')}" not in "${name}"`).toBe(true)
        // Joined with no separator: one URL may be painted as several text nodes (<wbr> after each slash).
        const painted = runs.join('')
        for (const u of urls) expect(painted.includes(u), `${ctx}: button paints ${u}`).toBe(false)
      }

      const wraps = Array.from(container.querySelectorAll('.room-wrap'))
      expect(wraps).toHaveLength(n)
      wraps.forEach((w, i) => {
        const { url, taskLabel: task } = reports[i]
        const buttons = Array.from(w.querySelectorAll('button'))
        const room = w.querySelector('.room-button')
        expect(room, ctx).not.toBeNull()
        expect(accName(room as Element), ctx).toBe(`${LABELS[reports[i].verdict.status]}: ${named(url, task)}`)
        const patrolName = task ? `Patrol ${task} on ${url}` : `Patrol ${url}`
        const patrol = buttons.find((b) => accName(b) === patrolName)
        const remove = buttons.find((b) => accName(b) === `Remove ${named(url, task)}`)
        expect(patrol, `${ctx}: no "${patrolName}"`).toBeDefined()
        expect(remove, `${ctx}: no Remove`).toBeDefined()
        for (const b of [patrol, remove] as Element[]) {
          const painted = visibleRuns(b).join(' ')
          expect(painted.length > 0 && accName(b).startsWith(painted), `${ctx}: "${painted}" does not begin "${accName(b)}"`).toBe(true)
        }
      })
      cleanup()
    }
  }, 120_000)
})

describe('Requirement 47 examples', () => {
  it('shows short labels and keeps the full names', async () => {
    const url = 'https://haadesx.github.io/Kiroween26/fixtures/'
    serve([report(0, url, 'cursed-checkout', 'trap'), report(1, 'http://127.0.0.1:9/', undefined, 'error')])
    render(<App />)
    const patrol = await screen.findByRole('button', { name: `Patrol cursed-checkout on ${url}` })
    expect(patrol.textContent?.trim()).toBe('Patrol cursed-checkout')
    expect(screen.getByRole('button', { name: `Remove ${url} (cursed-checkout)` }).textContent?.trim()).toBe('Remove')
    expect(screen.getByRole('button', { name: 'Patrol http://127.0.0.1:9/' }).textContent?.trim()).toBe('Patrol')
    const room = screen.getByRole('button', { name: `No keyboard exit: ${url} (cursed-checkout)` })
    expect(room.querySelector('.room-url')?.textContent).toBe('haadesx.github.io/Kiroween26/fixtures/')
  })
})

// ---- contrast of the room card colours (design note v1.13.3) -------------------------------

const css = readFileSync(join(process.cwd(), 'src', 'styles.css'), 'utf8')

function cssVar(name: string): string {
  const m = new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})\\s*;`).exec(css)
  if (!m) throw new Error(`--${name} is not a 6-digit hex colour in styles.css`)
  return m[1]
}

/** WCAG 2.x relative luminance and contrast ratio. */
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

describe('room card colours', () => {
  it('the contrast helper matches known WCAG values', () => {
    expect(contrast('#000000', '#ffffff')).toBeCloseTo(21, 5)
    expect(contrast('#777777', '#ffffff')).toBeCloseTo(4.48, 2)
  })

  it.each([
    ['fg', 'panel', 4.5],
    ['fg', 'bg', 4.5],
    ['muted', 'panel', 4.5],
    ['muted', 'bg', 4.5],
    ['accent', 'panel', 4.5],
    ['border', 'panel', 3],
    ['border', 'bg', 3],
  ])('--%s on --%s is at least %s:1', (fg, bg, min) => {
    expect(contrast(cssVar(fg), cssVar(bg))).toBeGreaterThanOrEqual(min)
  })
})
