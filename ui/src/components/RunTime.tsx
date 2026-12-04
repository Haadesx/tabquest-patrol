import type { ReactElement } from 'react'
import { formatTime } from '../roomModel'

/** v1.13.2 (Requirement 46.3): a run time, readable, in a <time> element that keeps the stored value. */
export default function RunTime({ value }: { value: string | null }): ReactElement {
  if (value === null) return <>{formatTime(null)}</>
  return <time dateTime={value}>{formatTime(value)}</time>
}
