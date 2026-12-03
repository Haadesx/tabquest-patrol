import type { ReactElement } from 'react'

export default function EmptyState(): ReactElement {
  return (
    <section className="empty-state">
      <h2>The halls are empty</h2>
      <p>
        No Targets yet. Add one with the Add a Target form below: a page URL and either the text the page must show when
        the task is done, or a TabQuest task file. You can also ask the Patrol agent in chat; its patrol_add_target tool
        asks for your approval first. The TabQuest CLI does the exploring.
      </p>
    </section>
  )
}
