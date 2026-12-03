import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, beforeEach } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'

// v1.7 (issue #24): saving TABQUEST_HOME never drops focus (Requirement 37).
// The save has three outcomes; each test drives one with the keyboard and checks 37.4 after it.

const FIELD = 'Path to a built TabQuest checkout (TABQUEST_HOME)'
const unset = { targetCount: 0, tabquestHomeSource: 'unset', cliFound: false, latestRunAt: null }
const notBuilt = {
  targetCount: 0,
  tabquestHomeSource: 'state',
  cliFound: false,
  latestRunAt: null,
  tabquestHome: 'C:/tq',
  cliProblem: { code: 'cli-not-built', message: 'The TabQuest CLI is not built: packages/cli/dist/bin.js is missing under TABQUEST_HOME.' },
}
const found = { targetCount: 0, tabquestHomeSource: 'state', cliFound: true, latestRunAt: null, tabquestHome: 'C:/tq' }

/** Serves `before` as the state until the first POST, then `after`. */
function serve(before: object, after: object): void {
  let saved = false
  mockApi.get.mockImplementation(async (path: string) => {
    if (path.endsWith('/targets')) return { targets: [] }
    if (path.endsWith('/report')) return { reports: [] }
    return saved ? after : before
  })
  mockApi.post.mockImplementation(async () => {
    saved = true
    return after
  })
}

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
})

function focusIsNotBody(): void {
  expect(document.activeElement).not.toBe(document.body)
  expect(document.activeElement).not.toBeNull()
}

describe('Requirement 37: saving TABQUEST_HOME never drops focus', () => {
  it('37.1: when setup is no longer needed, focus moves to the heading and the save is announced', async () => {
    const user = userEvent.setup()
    serve(unset, found)
    render(<App />)
    await user.type(await screen.findByLabelText(FIELD), 'C:/tq{Enter}')
    await waitFor(() => expect(screen.queryByLabelText(FIELD)).toBeNull())
    expect(screen.getByRole('heading', { level: 1, name: 'Patrol log' })).toHaveFocus()
    expect(screen.getByRole('status')).toHaveTextContent('TABQUEST_HOME saved. The TabQuest CLI was found.')
    focusIsNotBody()
  })

  it('37.2: when the CLI is still not found, the panel stays, focus stays on Save, and the problem is announced', async () => {
    const user = userEvent.setup()
    serve(unset, notBuilt)
    render(<App />)
    await user.type(await screen.findByLabelText(FIELD), 'C:/tq')
    const save = screen.getByRole('button', { name: 'Save TABQUEST_HOME' })
    save.focus()
    await user.keyboard('{Enter}')
    await waitFor(() =>
      expect(screen.getByRole('status')).toHaveTextContent(
        'TABQUEST_HOME saved, but the TabQuest CLI was not found. The TabQuest CLI is not built: packages/cli/dist/bin.js is missing under TABQUEST_HOME.',
      ),
    )
    expect(screen.getByRole('button', { name: 'Save TABQUEST_HOME' })).toHaveFocus()
    focusIsNotBody()
  })

  it('37.2: with no problem message, the announcement is the sentence alone', async () => {
    const user = userEvent.setup()
    serve(unset, { ...notBuilt, cliProblem: undefined })
    render(<App />)
    await user.type(await screen.findByLabelText(FIELD), 'C:/tq{Enter}')
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent(/^TABQUEST_HOME saved, but the TabQuest CLI was not found\.$/))
    expect(screen.getByLabelText(FIELD)).toHaveFocus()
    focusIsNotBody()
  })

  it('37.3: a refused save shows the route message, keeps the panel and keeps focus on Save', async () => {
    const user = userEvent.setup()
    serve(unset, unset)
    mockApi.post.mockRejectedValue(new Error('tabquestHome: must be an existing directory'))
    render(<App />)
    await user.type(await screen.findByLabelText(FIELD), 'C:/nope')
    const save = screen.getByRole('button', { name: 'Save TABQUEST_HOME' })
    save.focus()
    await user.keyboard('{Enter}')
    expect(await screen.findByRole('alert')).toHaveTextContent('tabquestHome: must be an existing directory')
    expect(screen.getByLabelText(FIELD)).toBeInTheDocument()
    expect(save).toHaveFocus()
    focusIsNotBody()
  })
})
