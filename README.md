# TabQuest Patrol

A haunted sentry for a Kiro Crew gateway. It schedules and reports **bounded keyboard audits** of web pages. Each audit presses Tab, Shift+Tab, Enter, Space and Escape within set limits and reports where focus gets stuck.

A result is not a WCAG compliance check and not proof that a page is accessible. A clean audit only says the bounded key sequences found nothing.

Only the TabQuest CLI explores pages. The agent, the skill, the backend routes and the dashboard page report, diff and explain what the CLI produced. Text inside a trace (titles, labels, explanations) is treated as untrusted data.

## Features

- **Patrols** run the TabQuest CLI for each Target, store the trace, and summarise it into a verdict, shown as a haunted room in the Patrol log with a text table beside it.
- **Run diff**: each run is compared with the previous usable run into `new`, `fixed` and `unchanged` Findings. The first run is a baseline.
- **Regression notifications** (v1.1): after a run, a Crew notification goes out for each `new` trap or blocked Finding, naming the Target URL, the Finding kind, the container, the CLI's explanation and the replay keys. A baseline run, an unchanged rerun, and `intentional-loop`, `completed` or `focus-lost` Findings send nothing. A run whose trace was truncated sends one inconclusive notice, never a trap alert.
- **Draft fix** (v1.1): a `Draft fix` button on each trap or blocked Finding opens a Markdown fix suggestion built from the Finding: Escape closes and focus returns to the opener, a real `<button aria-label="Close">`, the native `dialog.showModal()`, no `<div onclick>` actions. It also says whether the trace reached a close control and names the Playwright regression test that TabQuest codegen generated. The dialog itself follows those patterns.
- **Nightly patrol** cron, shipped paused.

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
| `POST run` | Run the CLI for one Target (`targetId`) or all. Each result carries `notification`: the type (`none`, `regression`, `inconclusive`), the alert count and how many were delivered. |
| `GET report[?targetId=]` | Verdict, diff and counts per Target. |
| `POST codegen` | Generate a Playwright regression spec from the latest trace. |
| `POST draft-fix` | `targetId` and `findingKey` (a `key` from the report diff): a Markdown fix draft for a trap or blocked Finding of the latest usable run, plus the codegen spec path relative to the app storage directory. Refuses an inconclusive run. |
| `GET state` / `POST state` | Target count, TABQUEST_HOME source, CLI found; set TABQUEST_HOME. |

## Verdicts and baseline

Verdict precedence: `trap`, then `blocked`, then `focus-lost`, then `completed`, then `intentional-loop`. A working modal is not a problem, so a completed task with an intentional loop alongside reads as `completed`; the Patrol log still shows an "intentional loop (escapable modal)" note with the warded circle. A truncated trace is `inconclusive` and never a trap. The CLI's Finding `kind` is copied, never reclassified.

The first run of a Target is a baseline: every Finding is `new`, and the UI labels it "baseline". Later runs diff against the previous usable run into `new`, `fixed` and `unchanged`.

## Notifications

The backend calls `state.notify("tabquest-patrol", title, body, meta=...)` on the gateway state that a route handler reaches as `request.app["state"]`. This is the in-gateway call the `issue-radar` reference app uses in `backend/watch.py`. It needs no extra manifest field beyond `permissions.events: ["notification"]`. Trace text in a notification is put on one line (control characters and line breaks become spaces) and clipped, so a trace cannot add lines of its own. If the gateway state has no `notify`, the run is still recorded and `delivered` is 0.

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

The cron `nightly-patrol` (`0 3 * * *`, silent) ships **paused**. Add your first Target, then resume it in the gateway. It reads `state`, then runs and reports each Target. The `run` route sends the notifications itself, so the cron's agent does not send them again. Disabling and re-enabling the app resets it to paused.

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

**v1.1, spec first.** For GitHub issue Haadesx/Kiroween26#120, Kiro first appended a v1.1 section to the spec: Requirements 15 to 18 in EARS form, design Properties 18 to 21, and tasks 18 to 22, leaving the existing numbering alone. Then it implemented them. Kiro read the Crew SDK and manifest docs in `.refs/`, found that they document no in-gateway notification call, and took `state.notify` from the installed `issue-radar` app (`backend/watch.py`) rather than inventing an API. The notification decision (`plan_notifications`) and the fix-draft builder (`build_fix_draft`, `close_control_presence`) are pure functions in `backend/patrol_core.py`. Hypothesis checks with 200 examples each that a baseline never notifies, that the alerts are exactly the new trap and blocked Findings, that an unchanged rerun is silent, and that a truncated run never alerts. Route tests use the fake CLI and a recording notifier. UI tests check the Draft fix dialog's focus flow (focus moves in, Escape closes, focus returns to the button).

## Licence

MIT. See `LICENSE`.
