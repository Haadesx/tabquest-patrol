import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, beforeEach } from 'vitest'
import { mockApi } from './stubs/app-sdk'
import App from '../src/App'

// v1.9 (issue #28): the setup panel shows the one-command setup line (Requirement 40.3).

const COMMAND_LABEL = 'One-command setup (run it in a terminal)'
const FIELD = 'Path to a built TabQuest checkout (TABQUEST_HOME)'
const command = "& 'C:\\Python\\python.exe' 'C:\\crew\\apps\\tabquest-patrol\\scripts\\setup_tabquest.py' 'C:\\Users\\o''brien\\tabquest'"
const unset = {
  targetCount: 0,
  tabquestHomeSource: 'unset',
  cliFound: false,
  latestRunAt: null,
  cliProblem: { code: 'tabquest-home-unset', message: 'TABQUEST_HOME is not set.' },
  setupCommand: command,
}

function serve(state: object): void {
  mockApi.get.mockImplementation(async (path: string) => {
    if (path.endsWith('/targets')) return { targets: [] }
    if (path.endsWith('/report')) return { reports: [] }
    return state
  })
}

beforeEach(() => {
  mockApi.get.mockReset()
  mockApi.post.mockReset()
})

describe('Requirement 40.3: the setup panel shows the setup command', () => {
  it('shows the exact command in a read-only field with a label and the note', async () => {
    serve(unset)
    render(<App />)
    const field = await screen.findByLabelText(COMMAND_LABEL)
    expect(field.tagName).toBe('TEXTAREA')
    expect(field).toHaveValue(command)
    expect(field).toHaveAttribute('readonly')
    expect(field).toHaveAccessibleDescription(/downloads TabQuest at a pinned version.*Patrol does not run it/)
  })

  it('is reached with Tab before the TABQUEST_HOME field, selects all on focus and cannot be edited', async () => {
    const user = userEvent.setup()
    serve(unset)
    render(<App />)
    const field = (await screen.findByLabelText(COMMAND_LABEL)) as HTMLTextAreaElement
    const pathField = screen.getByLabelText(FIELD)
    while (document.activeElement !== field) await user.tab()
    // user-event selects a field's text on Tab by itself, so check the page's own
    // select-on-focus with a focus that selects nothing.
    act(() => {
      field.setSelectionRange(0, 0)
      field.blur()
      field.focus()
    })
    expect(field.selectionStart).toBe(0)
    expect(field.selectionEnd).toBe(command.length)
    await user.keyboard('x')
    expect(field).toHaveValue(command)
    await user.tab()
    expect(pathField).toHaveFocus()
  })

  it('is absent when the state has no setup command', async () => {
    const { setupCommand: _drop, ...noCommand } = unset
    void _drop
    serve(noCommand)
    render(<App />)
    await screen.findByLabelText(FIELD)
    expect(screen.queryByLabelText(COMMAND_LABEL)).toBeNull()
  })
})
