# TabQuest Patrol

A haunted sentry for a Kiro Crew gateway. It schedules and reports **bounded keyboard audits** of web pages. Each audit presses Tab, Shift+Tab, Enter, Space and Escape within set limits and reports where focus gets stuck.

A result is not a WCAG compliance check and not proof that a page is accessible. A clean audit only says the bounded key sequences found nothing.

Only the TabQuest CLI explores pages. The agent, the skill, the backend routes and the dashboard page report, diff and explain what the CLI produced. Text inside a trace (titles, labels, explanations) is treated as untrusted data.

## Why

Keyboard traps pass static scans. A modal whose close button is a `<div>` has valid markup and no key leaves it. Finding it takes real key presses, so the app drives the TabQuest CLI on a schedule and tells you what changed since the last run.

## Requirements

- Kiro Crew gateway 0.13.0 or later.
- `node` on the PATH, for the TabQuest CLI only. The app itself needs only the gateway's Python.
- A built TabQuest checkout (see `TABQUEST_HOME`).
- `npm` to build the dashboard page (the install step runs it).

The app makes no network requests. The CLI's browser makes the page requests.

## Install

Local path install through the gateway API, then enable:

```bash
curl -X POST http://localhost:5476/api/apps/install \
  -H 'Content-Type: application/json' \
  -d '{"source": "/path/to/tabquest-patrol"}'
curl -X POST http://localhost:5476/api/apps/tabquest-patrol/enable
```

Or open the App Store in the dashboard and use "Install from local path". The install step runs `cd ui && npm install && npm run build`. A built `ui/dist/index.mjs` is also in the repository.

## TABQUEST_HOME

`TABQUEST_HOME` points at a built TabQuest checkout:

```bash
cd $TABQUEST_HOME && pnpm build
```

The app runs `node <TABQUEST_HOME>/packages/cli/dist/bin.js explore <task.json> --base <url> --out <trace.json>`. Set it in any of these ways. The saved value from the UI or the route wins over the environment variable.

- The "Patrol log" page: the setup panel shows while it is unset or the CLI is not found.
- The route: `POST /api/apps/tabquest-patrol/state` with `{"tabquestHome": "/path/to/tabquest"}`.
- The environment of the gateway process:
  - macOS and Linux: `export TABQUEST_HOME=/path/to/tabquest`
  - Windows (PowerShell): `$env:TABQUEST_HOME = "C:\path\to\tabquest"`, or `setx TABQUEST_HOME "C:\path\to\tabquest"` for new sessions.

## Routes

All under `/api/apps/tabquest-patrol/`.

| Route | Purpose |
| --- | --- |
| `GET targets` | List Targets with latest status. |
| `POST targets` | Add a Target: `url` plus exactly one of `taskPath` or `goalText`. |
| `DELETE targets?targetId=` | Remove a Target and its traces. |
| `POST run` | Run the CLI for one Target (`targetId`) or all. |
| `GET report[?targetId=]` | Verdict, diff and counts per Target. |
| `POST codegen` | Generate a Playwright regression spec from the latest trace. |
| `GET state` / `POST state` | Target count, TABQUEST_HOME source, CLI found; set TABQUEST_HOME. |

## Verdicts and baseline

Verdict precedence: `trap`, then `blocked`, then `focus-lost`, then `completed`, then `intentional-loop`. A working modal is not a problem, so a completed task with an intentional loop alongside reads as `completed`; the Patrol log still shows an "intentional loop (escapable modal)" note with the warded circle. A truncated trace is `inconclusive` and never a trap. The CLI's Finding `kind` is copied, never reclassified.

The first run of a Target is a baseline: every Finding is `new`, and the UI labels it "baseline". Later runs diff against the previous usable run into `new`, `fixed` and `unchanged`.

## Storage

One JSON store (schema-versioned, atomic writes) in the app storage directory, with traces as separate files beside it. Generated task files and codegen output live in the same directory.

## Patrol log legend

| Room | Status | Meaning |
| --- | --- | --- |
| Chained door | No keyboard exit (`trap`) | Focus enters a container and no key leaves it. |
| Barred gate | Blocked (`blocked`) | The goal could not be reached with the keys. |
| Warded circle | Warded loop (`intentional-loop`) | Focus cycles but a key leaves. |
| Open door | Goal reached (`completed`) | The goal was reached within the audit bounds. |
| Unlit lantern | Focus lost (`focus-lost`) | Focus fell to nothing. |
| Fog | Inconclusive (`inconclusive`) | The exploration hit its bounds. |
| Cracked mirror | Patrol error (`error`) | The run failed before a verdict. |
| Empty room | Not yet patrolled (`not-run`) | No run exists. |

Every room has a text label and the page has a text table with the same data.

## Nightly patrol

The cron `nightly-patrol` (`0 3 * * *`, silent) ships **paused**. Add your first Target, then resume it in the gateway. It reads `state`, runs and reports each Target, and notifies only for a `new` trap or blocked Finding in a non-baseline report. Disabling and re-enabling the app resets it to paused.

## Platforms

macOS, Linux and Windows are supported by design. **Windows is unverified** until a Windows run of the build and test suite has passed on a clean machine. The development run in `docs/live-acceptance.md` was on Windows 10 with the real CLI.

## Live acceptance

`scripts/live_acceptance.py` (opt-in: `PATROL_E2E=1` and `TABQUEST_HOME`) drives the backend's own route functions against the Kiroween fixture site and records the result in `docs/live-acceptance.md`, with reports in `docs/evidence/`. Last recorded verdicts: `cursed-checkout` is `trap`, `haunted-settings` is `completed`, and `cursed-checkout-fixed` is `completed`. Both also carry an `intentional-loop` Finding (a correct modal), which the UI shows as a warded-circle note.

## Development

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest backend/tests -q
cd ui && npm install && npm test && npm run build
```

## How Kiro built this

The app was specified and built with Kiro. Steering files in `.kiro/steering/` set product, tech and structure rules. The requirements, design and task list are in `.kiro/specs/tabquest-patrol/`. `docs/KIRO_LOG.md` lists each Kiro session, what it produced and the commit.

**Kiro hooks.** Two agent hooks in `.kiro/hooks/` run the test suites on save. `backend-tests.json` runs `node scripts/test-backend.mjs` when a file under `backend/` is saved. The script runs `pytest backend/tests -q -x` with the first Python it finds: `.venv/Scripts/python.exe`, then `.venv/bin/python.exe`, then `.venv/bin/python`, then `python3` or `python` on the PATH. `ui-tests.json` runs `npm --prefix ui test --silent` when a file under `ui/src/` is saved. Each has a 300-second timeout. Their matchers accept both `\` and `/` separators, so they work with Windows absolute paths.

The backend hook first called `.venv/bin/python.exe` directly. On Windows, hook commands run through cmd.exe, which cannot run that path and failed with `'.venv' is not recognized as an internal or external command`. The Node script avoids cmd.exe's path rules; it does not use a shell.

## Licence

MIT. See `LICENSE`.
