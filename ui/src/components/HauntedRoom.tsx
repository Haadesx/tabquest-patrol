import { useId, useRef, useState } from 'react'
import type { KeyboardEvent, ReactElement } from 'react'
import { statusInfo, describeVerdict, hasIntentionalLoop, INTENTIONAL_LOOP_NOTE, targetName, displayUrl } from '../roomModel'
import type { Report, ShapeId } from '../roomModel'
import RunTime from './RunTime'

function Shape({ shape }: { shape: ShapeId }): ReactElement {
  const common = { fill: 'none', stroke: 'currentColor', strokeWidth: 3, strokeLinecap: 'round' as const }
  let body: ReactElement
  switch (shape) {
    case 'chained-door':
      body = (<><rect x="14" y="8" width="28" height="40" {...common} /><path d="M14 20 L42 36 M42 20 L14 36" {...common} /></>)
      break
    case 'barred-gate':
      body = (<><rect x="10" y="10" width="36" height="36" {...common} /><path d="M20 10 V46 M28 10 V46 M36 10 V46" {...common} /></>)
      break
    case 'warded-circle':
      body = (<><circle cx="28" cy="28" r="18" {...common} /><path d="M28 14 L28 20 M42 28 L36 28 M28 42 L28 36 M14 28 L20 28" {...common} /></>)
      break
    case 'open-door':
      body = (<><rect x="14" y="8" width="28" height="40" {...common} /><path d="M14 8 L30 14 V42 L14 48" {...common} /></>)
      break
    case 'lantern-out':
      body = (<><path d="M20 14 H36 V40 H20 Z M24 14 V8 H32 V14" {...common} /><path d="M24 24 L32 32 M32 24 L24 32" {...common} /></>)
      break
    case 'fog':
      body = (<><path d="M10 22 H40 M16 30 H46 M10 38 H38" {...common} strokeDasharray="6 4" /></>)
      break
    case 'cracked-mirror':
      body = (<><ellipse cx="28" cy="28" rx="16" ry="20" {...common} /><path d="M28 8 L24 24 L32 30 L26 48" {...common} /></>)
      break
    default:
      body = (<rect x="12" y="12" width="32" height="32" {...common} strokeDasharray="3 5" />)
  }
  return (
    <svg className="room-shape" data-shape={shape} viewBox="0 0 56 56" width="56" height="56" aria-hidden="true" focusable="false">
      {body}
    </svg>
  )
}

interface Props {
  report: Report
}

export default function HauntedRoom({ report }: Props): ReactElement {
  const [open, setOpen] = useState(false)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const detailId = useId()
  const info = statusInfo(report.verdict.status)
  const findings = report.verdict.findings ?? []
  const warded = hasIntentionalLoop(report.verdict)
  const wardedInfo = statusInfo('intentional-loop')

  const onKeyDown = (e: KeyboardEvent<HTMLElement>): void => {
    if (e.key === 'Escape' && open) {
      e.stopPropagation()
      setOpen(false)
      buttonRef.current?.focus()
    }
  }

  return (
    <article className={`room room-${info.status}`} onKeyDown={onKeyDown}>
      <button
        type="button"
        ref={buttonRef}
        className="room-button"
        aria-expanded={open}
        aria-controls={detailId}
        aria-label={`${info.label}: ${targetName(report)}`}
        onClick={() => setOpen((v) => !v)}
      >
        <Shape shape={info.shape} />
        <span className="room-label">{info.label}</span>
        <span className="room-url">
          {displayUrl(report.url)
            .split(/(?<=\/)/)
            .map((part, i) => (
              <span key={i}>
                {part}
                <wbr />
              </span>
            ))}
        </span>
        {report.taskLabel && <span className="room-task">{report.taskLabel}</span>}
      </button>
      {warded && (
        <p className="room-note" data-note="intentional-loop">
          <Shape shape={wardedInfo.shape} />
          <span>{INTENTIONAL_LOOP_NOTE}</span>
        </p>
      )}
      <p className="room-time">Latest run: <RunTime value={report.latestRunAt} /></p>
      <div id={detailId} className="room-detail" hidden={!open}>
        <p>{describeVerdict(report.verdict)}</p>
        {report.verdict.status === 'error' && <p>{report.verdict.message ?? 'The run failed.'}</p>}
        {findings.length > 0 && (
          <ul>
            {findings.map((f) => (
              <li key={`${f.kind}-${f.ordinal}`}>
                <strong>{f.kind}</strong>
                {f.container !== null && <> in {f.container}</>}
                {f.replay.length > 0 && <>. Keys: {f.replay.join(', ')}</>}
                {f.explanation && <>. {f.explanation}</>}
              </li>
            ))}
          </ul>
        )}
      </div>
    </article>
  )
}
