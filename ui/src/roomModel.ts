// Display model for the Patrol log. Wording is plain and exact: the page reports a
// bounded keyboard audit and never concludes that a page is compliant or accessible.

export type VerdictStatus =
  | 'trap'
  | 'blocked'
  | 'intentional-loop'
  | 'completed'
  | 'focus-lost'
  | 'inconclusive'
  | 'error'
  | 'not-run'

export type ShapeId =
  | 'chained-door'
  | 'barred-gate'
  | 'warded-circle'
  | 'open-door'
  | 'lantern-out'
  | 'fog'
  | 'cracked-mirror'
  | 'empty-room'

export interface StatusInfo {
  status: VerdictStatus
  label: string
  shape: ShapeId
  description: string
}

export const STATUS_TABLE: readonly StatusInfo[] = [
  { status: 'trap', label: 'No keyboard exit', shape: 'chained-door', description: 'focus enters a container and no key leaves it' },
  { status: 'blocked', label: 'Blocked', shape: 'barred-gate', description: 'the goal could not be reached with the keys' },
  { status: 'intentional-loop', label: 'Warded loop', shape: 'warded-circle', description: 'focus cycles inside a container that has an exit' },
  { status: 'completed', label: 'Goal reached', shape: 'open-door', description: 'the goal was reached within the audit bounds' },
  { status: 'focus-lost', label: 'Focus lost', shape: 'lantern-out', description: 'focus fell to nothing after an action' },
  { status: 'inconclusive', label: 'Inconclusive', shape: 'fog', description: 'the exploration hit its bounds and the result is inconclusive' },
  { status: 'error', label: 'Patrol error', shape: 'cracked-mirror', description: 'the run failed before a verdict' },
  { status: 'not-run', label: 'Not yet patrolled', shape: 'empty-room', description: 'no run exists for this target' },
]

export const COMPLETED_WORDING = 'the goal was reached within the audit bounds'
export const TRUNCATED_MESSAGE = 'the exploration hit its bounds and the result is inconclusive'

export function statusInfo(status: string): StatusInfo {
  return STATUS_TABLE.find((s) => s.status === status) ?? STATUS_TABLE[STATUS_TABLE.length - 1]
}

export interface Finding {
  kind: string
  container: string | null
  replay: string[]
  explanation: string
  ordinal: number
}

export interface Verdict {
  status: string
  reason?: string
  message?: string
  findings?: Finding[]
}

export type DiffStatus = 'new' | 'fixed' | 'unchanged' | 'unseen'

export interface DiffEntry {
  status: DiffStatus
  key: string
  finding: Finding
}

export interface Diff {
  hasPreviousRun: boolean
  baseline: boolean
  entries: DiffEntry[]
}

export interface Counts {
  new: number
  fixed: number
  unchanged: number
  unseen?: number
}

export interface DiffBasis {
  later: string
  earlier: string | null
  laterStatus?: string
  laterReason?: string | null
}

export interface Report {
  targetId: string
  url: string
  taskLabel?: string
  verdict: Verdict
  latestRunAt: string | null
  runId: string | null
  diff: Diff | null
  diffBasis?: DiffBasis | null
  counts: Counts
  /** v1.12 (Requirement 44): every stored run, newest first. */
  history?: HistoryEntry[]
}

export interface HistoryChange {
  baseline: boolean
  new: number
  fixed: number
  unchanged: number
  unseen: number
}

export interface HistoryEntry {
  runId: string
  startedAt: string
  status: string
  exitCode: number | null
  findingCount: number
  change: HistoryChange | null
}

export interface ReportsResponse {
  reports: Report[]
}

export interface TargetItem {
  targetId: string
  url: string
  taskLabel?: string
  status: string
  latestRunAt: string | null
}

export interface TargetsResponse {
  targets: TargetItem[]
}

export interface StateInfo {
  targetCount: number
  tabquestHomeSource: 'state' | 'environment' | 'unset'
  cliFound: boolean
  latestRunAt: string | null
  tabquestHome?: string
  cliProblem?: { code: string; message: string }
  /** v1.9 (Requirement 40): the one-command setup line, present while the CLI is missing. */
  setupCommand?: string
}

export function countEntries(entries: readonly DiffEntry[]): Counts {
  const counts: Counts = { new: 0, fixed: 0, unchanged: 0 }
  for (const e of entries) counts[e.status] += 1
  return counts
}

export function entriesOf(diff: Diff | null, status: DiffStatus): DiffEntry[] {
  return diff ? diff.entries.filter((e) => e.status === status) : []
}

export const INTENTIONAL_LOOP_NOTE = 'intentional loop (escapable modal)'

export function hasIntentionalLoop(v: Verdict): boolean {
  return (v.findings ?? []).some((f) => f.kind === 'intentional-loop')
}

export function describeVerdict(v: Verdict): string {
  if (v.status === 'inconclusive' && v.reason === 'truncated') return TRUNCATED_MESSAGE
  return statusInfo(v.status).description
}

const STORED_TIME = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(\.\d+)?(Z|([+-])(\d{2}):(\d{2}))$/

/**
 * v1.13.2 (Requirement 46): a stored run time as `YYYY-MM-DD HH:MM:SS UTC`, the same instant to
 * the second. Pure and independent of the machine's time zone: it never parses with `new Date(s)`.
 * `null` is `never`; a value it cannot read (not the stored form, or a field out of range) is
 * returned unchanged rather than guessed.
 */
export function formatTime(iso: string | null): string {
  if (iso === null) return 'never'
  const m = STORED_TIME.exec(iso)
  if (m === null) return iso
  const [y, mo, d, h, mi, s] = m.slice(1, 7).map(Number)
  const offH = m[10] === undefined ? 0 : Number(m[10])
  const offM = m[11] === undefined ? 0 : Number(m[11])
  if (mo < 1 || mo > 12 || h > 23 || mi > 59 || s > 59 || offH > 14 || offM > 59) return iso
  const leap = (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0
  const daysInMonth = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mo - 1]
  if (d < 1 || d > daysInMonth) return iso
  const sign = m[9] === '-' ? -1 : 1
  // setUTCFullYear, not Date.UTC: Date.UTC reads a year below 100 as 19xx.
  const local = new Date(0)
  local.setUTCFullYear(y, mo - 1, d)
  local.setUTCHours(h, mi, s, 0)
  const utc = new Date(local.getTime() - sign * (offH * 60 + offM) * 60000)
  if (utc.getUTCFullYear() < 0 || utc.getUTCFullYear() > 9999) return iso
  const p = (n: number, w = 2): string => String(n).padStart(w, '0')
  return (
    `${p(utc.getUTCFullYear(), 4)}-${p(utc.getUTCMonth() + 1)}-${p(utc.getUTCDate())} ` +
    `${p(utc.getUTCHours())}:${p(utc.getUTCMinutes())}:${p(utc.getUTCSeconds())} UTC`
  )
}

// ---- v1.1: draft fix --------------------------------------------------------

export const DRAFT_FIX_KINDS: readonly string[] = ['trap', 'blocked']

export interface DraftFixResponse {
  targetId: string
  findingKey: string
  kind: string
  closeControl: 'native-button' | 'non-native' | 'absent' | 'unknown'
  markdown: string
  /** v1.11 (Requirement 43.2): `source` is the spec text, or `sourceProblem` says why it is left out. */
  regressionTest: { path: string; fileName: string; source?: string; sourceProblem?: string } | null
  regressionTestProblem?: { code: string; message: string }
  /** v1.13 (Requirement 45): the Finding as issue text; absent from an older backend. */
  issue?: { title: string; body: string }
}

/** A "Draft fix" button belongs to a trap or blocked finding still present in a diffed run that is not inconclusive. */
export function canDraftFix(report: Report, entry: DiffEntry): boolean {
  if (entry.status === 'fixed') return false
  if (!DRAFT_FIX_KINDS.includes(entry.finding.kind)) return false
  return report.diffBasis?.laterStatus !== 'inconclusive'
}

// The URL plus the task, so Targets on one URL can be told apart (spec Requirement 20).
// Older backends send no taskLabel: then the URL alone.
export function targetName(r: { url: string; taskLabel?: string }): string {
  return r.taskLabel ? `${r.url} (${r.taskLabel})` : r.url
}

export function runButtonText(r: { url: string; taskLabel?: string }): string {
  return r.taskLabel ? `Patrol ${r.taskLabel} on ${r.url}` : `Patrol ${r.url}`
}

/** The run button's visible text, a prefix of its name `runButtonText` (Requirement 47.1). */
export function runButtonLabel(r: { taskLabel?: string }): string {
  return r.taskLabel ? `Patrol ${r.taskLabel}` : 'Patrol'
}

/** The URL as the room paints it: without `http://` or `https://`, nothing else changed (Requirement 47.3). */
export function displayUrl(url: string): string {
  return url.replace(/^https?:\/\//i, '')
}

// ---- v1.5: manage Targets on the page (issue #16) ---------------------------

export type TaskMode = 'goal' | 'path'

export type TargetRequest =
  | { ok: true; body: { url: string; goalText: string } | { url: string; taskPath: string } }
  | { ok: false; field: 'url' | 'value'; message: string }

/**
 * The `POST targets` body for the Add a Target form (Requirement 31.2, 31.3, Property 34).
 * Only emptiness is checked here; the route judges URLs, goals and task files.
 */
export function targetRequest(url: string, mode: TaskMode, value: string): TargetRequest {
  const u = url.trim()
  const v = value.trim()
  if (!u) return { ok: false, field: 'url', message: 'URL is required.' }
  if (!v) return { ok: false, field: 'value', message: mode === 'goal' ? 'Goal text is required.' : 'Task file path is required.' }
  return { ok: true, body: mode === 'goal' ? { url: u, goalText: v } : { url: u, taskPath: v } }
}

/** The form field a refused `POST targets` points at (Requirement 31.4): `url`, else the value field. */
export function errorField(e: unknown): 'url' | 'value' {
  const text = e instanceof Error ? e.message : typeof e === 'string' ? e : ''
  const m = /^API \d{3}:\s*([\s\S]*)$/.exec(text.trim())
  if (!m) return 'value'
  try {
    const field = (JSON.parse(m[1]) as { error?: { field?: unknown } } | null)?.error?.field
    return field === 'url' ? 'url' : 'value'
  } catch {
    return 'value'
  }
}

/** The Remove button's name, unique per Target like the run button (Requirement 32.1). */
export function removeButtonText(r: { url: string; taskLabel?: string }): string {
  return `Remove ${targetName(r)}`
}

// ---- v1.4: readable failure messages (issue #13) ---------------------------

/** "<kind> in <container>", or "<kind>, no container" (Requirement 30.2). */
export function findingText(f: { kind: string; container: string | null }): string {
  return f.container !== null ? `${f.kind} in ${f.container}` : `${f.kind}, no container`
}

/** The Draft fix button's accessible name, unique per Target (Requirement 30.3). */
export function draftFixName(report: { url: string; taskLabel?: string }, f: { kind: string; container: string | null }): string {
  return `Draft fix: ${findingText(f)} (${targetName(report)})`
}

const API_ERROR = /^API (\d{3}):\s*([\s\S]*)$/

/**
 * The sentence the page shows for a failed call (Requirement 28).
 *
 * The SDK throws `Error("API <status>: <body>")` (seen on Kiro Crew 0.14.0). A route
 * body `{"error": {"code", "message"}}` gives its message; a gateway body
 * `{"error": "<text>"}` gives "<text> (HTTP <status>)". `names` maps a targetId to the
 * Target's name, for the busy message.
 */
export function readableError(e: unknown, fallback: string, names: Readonly<Record<string, string>> = {}): string {
  const text = (e instanceof Error ? e.message : typeof e === 'string' ? e : '').trim()
  const m = API_ERROR.exec(text)
  if (!m) return text || fallback
  const status = m[1]
  const body = m[2].trim()
  let parsed: unknown
  try {
    parsed = JSON.parse(body)
  } catch {
    return body || `HTTP ${status}`
  }
  const err = (parsed as { error?: unknown } | null)?.error
  if (typeof err === 'string' && err.trim()) return `${err.trim()} (HTTP ${status})`
  if (err && typeof err === 'object') {
    const { code, message } = err as { code?: unknown; message?: unknown }
    if (code === 'busy' && typeof message === 'string') {
      const id = /target (\S+) is already in progress/.exec(message)?.[1]
      if (id && names[id]) return `A patrol of ${names[id]} is already running. Wait for it to finish.`
    }
    if (typeof message === 'string' && message.trim()) return message.trim()
  }
  return `The request failed (HTTP ${status}).`
}

// ---- v1.12: run history (Requirement 44.4) ----------------------------------

export function historySummary(runs: number): string {
  return `Run history (${runs} ${runs === 1 ? 'run' : 'runs'})`
}

/** `<start time>: <status label> (<change>)`, as Requirement 44.4 writes it. */
export function historyLine(e: HistoryEntry): string {
  const head = `${formatTime(e.startedAt)}: ${statusInfo(e.status).label}`
  if (e.change === null) return e.exitCode === null ? head : `${head} (exit ${e.exitCode})`
  if (e.change.baseline) return `${head} (baseline)`
  const parts: string[] = []
  if (e.change.new > 0) parts.push(`${e.change.new} new`)
  if (e.change.fixed > 0) parts.push(`${e.change.fixed} fixed`)
  if (e.change.unseen > 0) parts.push(`${e.change.unseen} not seen`)
  return `${head} (${parts.length > 0 ? parts.join(', ') : 'no change'})`
}