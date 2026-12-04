import type { ReactElement } from 'react'
import { statusInfo } from '../roomModel'
import type { Report } from '../roomModel'
import RunTime from './RunTime'

export default function TextTable({ reports }: { reports: Report[] }): ReactElement {
  return (
    <table className="text-table">
      <caption>Text version of the rooms</caption>
      <thead>
        <tr>
          <th scope="col">Target URL</th>
          <th scope="col">Task</th>
          <th scope="col">Status</th>
          <th scope="col">New</th>
          <th scope="col">Fixed</th>
          <th scope="col">Unchanged</th>
          <th scope="col">Latest run</th>
        </tr>
      </thead>
      <tbody>
        {reports.map((r) => (
          <tr key={r.targetId}>
            <th scope="row">{r.url}</th>
            <td>{r.taskLabel ?? ''}</td>
            <td>{statusInfo(r.verdict.status).label}</td>
            <td>{r.counts.new}</td>
            <td>{r.counts.fixed}</td>
            <td>{r.counts.unchanged}</td>
            <td>
              <RunTime value={r.latestRunAt} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
