import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, beforeEach } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'

// v1.10 (issue #34): the form says which URL a goal-text Target needs (Requirement 42).

const HINT =
  'Give the URL of the page where this flow happens, not a site index. From an index, Patrol also explores every linked page and often stops at its limits with an inconclusive result.'
const GOAL_FIELD = 'Goal text the page must show'
const PATH_FIELD = 'Path to a .task.json file on the gateway machine'
const okState = { targetCount: 0, tabquestHomeSource: 'environment', cliFound: true, latestRunAt: null }

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
  mockApi.get.mockImplementation(async (path: string) => {
    if (path.endsWith('/targets')) return { targets: [] }
    if (path.endsWith('/report')) return { reports: [] }
    return okState
  })
})

function describedBy(el: HTMLElement): string[] {
  return (el.getAttribute('aria-describedby') ?? '').split(/\s+/).filter(Boolean)
}

describe('Requirement 42: goal-text URL hint', () => {
  it('42.1: in goal mode the hint is shown and the goal field references it', async () => {
    render(<App />)
    const f = await screen.findByRole('region', { name: 'Add a Target' })
    const hint = within(f).getByText(HINT)
    const field = within(f).getByLabelText(GOAL_FIELD)
    expect(hint.id).not.toBe('')
    expect(describedBy(field)).toContain(hint.id)
    expect(field).toHaveAccessibleDescription(HINT)
  })

  it('42.2: in task-file mode the hint is gone and not referenced', async () => {
    const user = userEvent.setup()
    render(<App />)
    const f = await screen.findByRole('region', { name: 'Add a Target' })
    await user.click(within(f).getByRole('radio', { name: 'Task file path' }))
    expect(within(f).queryByText(HINT)).toBeNull()
    const field = within(f).getByLabelText(PATH_FIELD)
    expect(field.getAttribute('aria-describedby') ?? '').toBe('')
  })

  it('42.3: with an error in goal mode the field references both the error and the hint', async () => {
    const user = userEvent.setup()
    render(<App />)
    const f = await screen.findByRole('region', { name: 'Add a Target' })
    await user.type(within(f).getByLabelText('Page URL (http or https)'), 'https://x.test/')
    await user.click(within(f).getByRole('button', { name: 'Add Target' }))
    const alert = await within(f).findByRole('alert')
    const field = within(f).getByLabelText(GOAL_FIELD)
    const ids = describedBy(field)
    expect(ids).toContain(alert.id)
    expect(ids).toContain(within(f).getByText(HINT).id)
  })
})
