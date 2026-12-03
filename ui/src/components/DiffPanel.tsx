import type { ReactElement } from 'react'
import { canDraftFix, draftFixName, entriesOf, findingText, targetName } from '../roomModel'
import type { DiffEntry, DiffStatus, Report } from '../roomModel'

const GROUPS: readonly { status: DiffStatus; title: string; onlyIfAny?: boolean; note?: string }[] = [
  { status: 'new', title: 'New' },
  { status: 'fixed', title: 'Fixed' },
  { status: 'unchanged', title: 'Unchanged' },
  // Requirement 22: a truncated run fixes nothing.
  {
    status: 'unseen',
    title: 'Not seen (truncated run)',
    onlyIfAny: true,
    note: 'The latest run stopped at its bounds before reaching these earlier findings. They are not fixed.',
  },
]

interface Props {
  report: Report
  onDraftFix?: (report: Report, entry: DiffEntry, opener: HTMLButtonElement) => void
}

export default function DiffPanel({ report, onDraftFix }: Props): ReactElement | null {
  const diff = report.diff
  if (!diff) return null
  return (
    <section className="diff-panel" aria-label={`Changes for ${targetName(report)}`}>
      <h3>
        {targetName(report)}
        {diff.baseline && <span className="baseline-label"> (baseline)</span>}
      </h3>
      {diff.baseline && <p>baseline: this is the first run, so every finding is listed as new.</p>}
      {GROUPS.map((g) => {
        const items = entriesOf(diff, g.status)
        if (g.onlyIfAny && items.length === 0) return null
        return (
          <div key={g.status}>
            <h4>
              {g.title} ({items.length})
            </h4>
            {g.note && <p>{g.note}</p>}
            {items.length === 0 ? (
              <p>None.</p>
            ) : (
              <ul>
                {items.map((e) => (
                  <li key={e.key}>
                    <strong>{findingText(e.finding)}</strong>. Keys:{' '}
                    {e.finding.replay.join(', ') || 'none'}. {e.finding.explanation}
                    {onDraftFix && canDraftFix(report, e) && (
                      <>
                        {' '}
                        <button
                          type="button"
                          className="draft-fix-button"
                          aria-label={draftFixName(report, e.finding)}
                          onClick={(ev) => onDraftFix(report, e, ev.currentTarget)}
                        >
                          Draft fix
                        </button>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )
      })}
    </section>
  )
}
