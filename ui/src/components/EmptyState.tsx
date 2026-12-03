import type { ReactElement } from 'react'

export default function EmptyState(): ReactElement {
  return (
    <section className="empty-state">
      <h2>The halls are empty</h2>
      <p>
        No Targets yet. To add one, ask the Patrol agent in chat, for example: add https://example.com with the goal
        "reach the checkout confirmation". Its patrol_add_target tool asks for your approval first. You can also add one
        through the targets route from this page's developer console, as the README shows. The TabQuest CLI does the
        exploring.
      </p>
    </section>
  )
}
