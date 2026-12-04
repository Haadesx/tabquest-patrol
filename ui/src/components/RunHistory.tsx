import type { ReactElement } from 'react'
import { historyLine, historySummary } from '../roomModel'
import type { Report } from '../roomModel'

/** v1.12 (Requirement 44.4): a native disclosure with one text line per stored run. */
export default function RunHistory({ report }: { report: Report }): ReactElement | null {
  const history = report.history ?? []
  if (history.length === 0) return null
  return (
    <details className="run-history">
      <summary>{historySummary(history.length)}</summary>
      <ol>
        {history.map((e) => (
          <li key={e.runId}>{historyLine(e)}</li>
        ))}
      </ol>
    </details>
  )
}
