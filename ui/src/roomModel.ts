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

export function formatTime(iso: string | null): string {
  return iso ?? 'never'
}

// ---- v1.1: draft fix --------------------------------------------------------

export const DRAFT_FIX_KINDS: readonly string[] = ['trap', 'blocked']

export interface DraftFixResponse {
  targetId: string
  findingKey: string
  kind: string
  closeControl: 'native-button' | 'non-native' | 'absent' | 'unknown'
  markdown: string
  regressionTest: { path: string; fileName: string } | null
  regressionTestProblem?: { code: string; message: string }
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