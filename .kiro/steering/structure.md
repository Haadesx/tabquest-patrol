---
inclusion: always
---

# Structure

```
app.json                      manifest (repo root): agent, skill, paused cron, UI page, MCP server
agents/patrol.json            patrol agent; uses only the app's MCP tools (no shell, no HTTP)
skills/keyboard-trap-triage/  SKILL.md
backend/app_hooks.py          in-gateway hooks: register_routes, on_startup (starts the Relay), on_shutdown
backend/routes.py             route handlers and build_routes(); the MCP tools call the same handlers
backend/cli_runner.py         runs the TabQuest CLI (argument list, no shell, timeout); the only child process
backend/mcp_server.py         the patrol stdio MCP server: patrol_state, _targets, _add_target, _run, _report, _draft_fix
backend/mcp_launch.py         entry point Crew starts for the MCP server (python3 backend/mcp_launch.py)
backend/patrol_core.py        pure logic, no gateway imports (verdict, diff, identity, validation)
backend/storage.py            store, trace and outbox file I/O, atomic writes, cross-process locks
backend/setup_hint.py         the setupCommand text for GET state (builds a string; never runs the script)
backend/tests/                pytest and Hypothesis tests (test_readme.py checks the README and this file)
ui/                           React dashboard page "Patrol log" (Vite, externals); ui/dist is committed
scripts/                      test-backend.mjs (hook runner), live_acceptance.py (opt-in live run), setup_tabquest.py (one-command TabQuest setup the person runs; the app never runs it)
docs/                         WALKTHROUGH.md, REFERENCE.md, KIRO_BUILD.md, DEVELOPMENT.md (moved out of the README), KIRO_LOG.md, live-acceptance.md, evidence/
LICENSE                       MIT
README.md                     front page for judges: who it is for, why, quick start, features, "How Kiro built this", limits
.kiro/specs/                  specs: tabquest-patrol, patrol-ci, patrol-readme
.kiro/hooks/                  backend and UI test hooks
.refs/                        Kiro Crew docs (read-only references; local, gitignored)
```

- Routes live under `/api/apps/tabquest-patrol/`: `targets` (list, add, remove), `run`, `report`, `codegen`, `draft-fix`, `state`. They need the dashboard's signed-in session; an agent session has none and gets 403.
- The agent and the cron reach the app only through the MCP tools (`tabquest-patrol:patrol`), never through the HTTP routes.
- The cron `nightly-patrol` is declared in `app.json` with `"enabled": false` and `"silent": true`. Its message calls `patrol_state` first. Never describe it as running nightly: it ships paused. It has been seen firing on a schedule once, on the test gateway at a test time (`docs/evidence/cron-scheduled-run.md`); a run at 03:00 has not been watched.
- Notifications from an MCP-tool run go to the outbox; the Relay in the gateway delivers them with `state.notify`.
- `backend/patrol_core.py` does no I/O and imports nothing from the gateway or from `app_hooks.py`.
- The store is one JSON file in the app storage directory. Traces are separate files beside it.
