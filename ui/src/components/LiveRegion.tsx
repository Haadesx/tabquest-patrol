import type { ReactElement } from 'react'

export default function LiveRegion({ message }: { message: string }): ReactElement {
  return (
    <div className="visually-hidden" aria-live="polite" role="status">
      {message}
    </div>
  )
}
