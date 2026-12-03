import type { ReactElement } from 'react'
import { canDraftFix, entriesOf, targetName } from '../roomModel'
import type { DiffEntry, DiffStatus, Report } from '../roomModel'

const GROUPS: readonly { status: DiffStatus; title: string }[] = [
  { status: 'new', title: 'New' },
  { status: 'fixed', title: 'Fixed' },
  { status: 'unchanged', title: 'Unchanged' },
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
        return (
          <div key={g.status}>
            <h4>
              {g.title} ({items.length})
            </h4>
            {items.length === 0 ? (
              <p>None.</p>
            ) : (
              <ul>
                {items.map((e) => (
                  <li key={e.key}>
                    <strong>{e.finding.kind}</strong> in {e.finding.container ?? 'no container'}. Keys:{' '}
                    {e.finding.replay.join(', ') || 'none'}. {e.finding.explanation}
                    {onDraftFix && canDraftFix(report, e) && (
                      <>
                        {' '}
                        <button
                          type="button"
                          className="draft-fix-button"
                          aria-label={`Draft fix: ${e.finding.kind} in ${e.finding.container ?? 'no container'}`}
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
